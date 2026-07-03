import logging
import time
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.ai.factory import get_ai_service
from app.core.config import settings
from app.database.session import SessionLocal
from app.matching.engine import calculate_matching
from app.models.analysis_job import AnalysisJob
from app.models.analysis_result import AnalysisResult
from app.services.job_event_service import create_job_event
from app.services.text_extractor import extract_text
from app.storage.factory import get_storage_service
from worker.celery_app import celery_app

logger = logging.getLogger(__name__)


def run_analysis(message: dict) -> str:
    """Logic xử lý job dùng chung cho cả Celery task lẫn SQS consumer.

    Đọc file qua file key inline (Cách A): message["cv_file_key"]/["jd_file_key"].
    Trả "completed" | "skipped". Ném exception khi xử lý thất bại (để SQS redrive DLQ).
    """
    db = SessionLocal()
    start_time = time.time()
    job_id = UUID(message["job_id"])

    try:
        job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
        if not job:
            logger.warning("Job not found: %s", job_id)
            return "skipped"
        if job.status == "completed":
            logger.info("Job already completed, skip: %s", job_id)
            return "skipped"
        if job.status not in ("queued", "failed"):
            logger.info("Job not processable, skip: %s status=%s", job_id, job.status)
            return "skipped"

        old_status = job.status
        job.status = "processing"
        job.started_at = datetime.now(timezone.utc)
        job.updated_at = datetime.now(timezone.utc)
        create_job_event(db, job.id, "job_processing", old_status, "processing", "Worker started processing")
        db.commit()

        cv_key = message.get("cv_file_key") or job.cv_file_key
        jd_key = message.get("jd_file_key") or job.jd_file_key
        if not cv_key or not jd_key:
            raise ValueError("CV or JD file key missing")

        storage_service = get_storage_service()
        cv_content = storage_service.read(cv_key)
        jd_content = storage_service.read(jd_key)

        cv_text = extract_text(cv_content, cv_key)
        jd_text = extract_text(jd_content, jd_key)
        if not cv_text.strip() or not jd_text.strip():
            raise ValueError("Could not extract text from CV or JD")

        matching_result = calculate_matching(cv_text, jd_text)
        ai_input = dict(matching_result)
        ai_input["cv_text"] = cv_text
        ai_input["jd_text"] = jd_text

        ai_service = get_ai_service()
        try:
            ai_result = ai_service.generate_feedback(ai_input)
            ai_provider = settings.ai_provider
            if settings.ai_provider == "gemini":
                ai_model = settings.gemini_model
            elif settings.ai_provider == "openai":
                ai_model = settings.openai_model
            elif settings.ai_provider == "ollama":
                ai_model = settings.ollama_model
            else:
                ai_model = settings.ai_model
        except Exception as ai_exc:
            logger.exception("AI service failed, fallback to mock: %s", ai_exc)
            from app.ai.mock_ai import MockAIService

            ai_result = MockAIService().generate_feedback(matching_result)
            ai_provider = "mock_fallback"
            ai_model = "mock-v1"

        processing_time = round(time.time() - start_time, 3)

        raw_result = dict(matching_result)
        raw_result["risk_flags"] = ai_result.get("risk_flags", [])
        raw_result["recommendations"] = ai_result.get("recommendations", {})

        result = AnalysisResult(
            job_id=job.id,
            matching_score=matching_result["matching_score"],
            skill_score=matching_result["skill_score"],
            experience_score=matching_result["experience_score"],
            education_score=matching_result["education_score"],
            matched_skills=matching_result["matched_skills"],
            missing_skills=matching_result["missing_skills"],
            extra_skills=matching_result["extra_skills"],
            summary=ai_result.get("summary"),
            strengths=ai_result.get("strengths", []),
            weaknesses=ai_result.get("weaknesses", []),
            improvement_suggestions=ai_result.get("improvement_suggestions", []),
            interview_questions=ai_result.get("interview_questions", []),
            raw_matching_result=raw_result,
            ai_provider=ai_provider,
            ai_model=ai_model,
            processing_time_seconds=processing_time,
        )
        db.add(result)

        old_status = job.status
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.updated_at = datetime.now(timezone.utc)
        create_job_event(db, job.id, "job_completed", old_status, "completed", "Analysis completed successfully")
        db.commit()
        logger.info("Job completed: %s", job_id)
        return "completed"

    except Exception as exc:
        db.rollback()
        job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
        if job:
            old_status = job.status
            job.status = "failed"
            job.error_code = exc.__class__.__name__
            job.error_message = str(exc)[:1000]
            job.failed_at = datetime.now(timezone.utc)
            job.updated_at = datetime.now(timezone.utc)
            job.retry_count = (job.retry_count or 0) + 1
            create_job_event(
                db,
                job.id,
                "job_failed",
                old_status,
                "failed",
                "Worker failed to process job",
                {"error_code": job.error_code},
            )
            db.commit()
        logger.exception("Job failed: %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(name="worker.tasks.process_analysis_job", bind=True, max_retries=3, default_retry_delay=30)
def process_analysis_job(self, message: dict):
    """Celery wrapper (local dev). Giữ hành vi cũ: lỗi đã ghi DB, không làm task chết broker."""
    try:
        return run_analysis(message)
    except IntegrityError as exc:
        raise self.retry(exc=exc)
    except Exception:
        # Trạng thái failed đã được ghi trong run_analysis; nuốt lỗi để không lặp vô hạn ở Celery.
        return "failed"
