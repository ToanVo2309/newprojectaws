import json

import requests

from app.ai.base import AIService
from app.core.config import settings


class OpenAIService(AIService):
    def generate_feedback(self, matching_result: dict) -> dict:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when AI_PROVIDER=openai")

        response = requests.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.openai_model,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are an HR screening assistant. Analyze the candidate CV against the job "
                            "description. Return Vietnamese JSON only. Do not invent facts that are not supported "
                            "by the CV or JD. Focus on preliminary fit, gaps, recruiter notes, candidate "
                            "improvements, and interview questions."
                        ),
                    },
                    {
                        "role": "user",
                        "content": self._build_prompt(matching_result),
                    },
                ],
            },
            timeout=settings.ai_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return normalize_ai_feedback(json.loads(content))

    def _build_prompt(self, matching_result: dict) -> str:
        cv_text = str(matching_result.get("cv_text", ""))[: settings.max_ai_text_chars]
        jd_text = str(matching_result.get("jd_text", ""))[: settings.max_ai_text_chars]
        structured = {
            key: value
            for key, value in matching_result.items()
            if key not in {"cv_text", "jd_text"}
        }

        return json.dumps(
            {
                "task": "Evaluate this CV against this JD and provide actionable screening feedback.",
                "required_output_schema": {
                    "summary": "string",
                    "strengths": ["string"],
                    "weaknesses": ["string"],
                    "risk_flags": ["string"],
                    "recommendations": {
                        "for_recruiter": ["string"],
                        "for_candidate": ["string"],
                    },
                    "improvement_suggestions": ["string"],
                    "interview_questions": ["string"],
                },
                "matching_metrics": structured,
                "cv_text": cv_text,
                "job_description_text": jd_text,
            },
            ensure_ascii=False,
        )


def normalize_ai_feedback(data: dict) -> dict:
    recommendations = data.get("recommendations") or {}
    candidate_recs = recommendations.get("for_candidate") or data.get("improvement_suggestions") or []
    recruiter_recs = recommendations.get("for_recruiter") or []

    return {
        "summary": data.get("summary") or "",
        "strengths": _as_list(data.get("strengths")),
        "weaknesses": _as_list(data.get("weaknesses")),
        "risk_flags": _as_list(data.get("risk_flags")),
        "recommendations": {
            "for_recruiter": _as_list(recruiter_recs),
            "for_candidate": _as_list(candidate_recs),
        },
        "improvement_suggestions": _as_list(candidate_recs),
        "interview_questions": _as_list(data.get("interview_questions")),
    }


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    return [text] if text else []
