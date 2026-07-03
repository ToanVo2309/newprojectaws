import json

import requests

from app.ai.base import AIService
from app.ai.openai_ai import normalize_ai_feedback
from app.core.config import settings


class GeminiAIService(AIService):
    def generate_feedback(self, matching_result: dict) -> dict:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when AI_PROVIDER=gemini")

        headers = {"x-goog-api-key": settings.gemini_api_key}

        response = requests.post(
            f"{settings.gemini_base_url.rstrip('/')}/models/{settings.gemini_model}:generateContent",
            headers=headers,
            json={
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": self._build_prompt(matching_result)}],
                    }
                ],
                "generationConfig": {
                    "temperature": 0.2,
                    "responseMimeType": "application/json",
                },
            },
            timeout=settings.ai_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        content = data["candidates"][0]["content"]["parts"][0]["text"]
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
                "role": "You are an HR recruiting assistant.",
                "task": (
                    "Evaluate the CV against the job description. Use only the provided CV/JD text "
                    "and matching metrics. Do not invent experience or skills. Return valid JSON in "
                    "Vietnamese only, following the schema exactly."
                ),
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