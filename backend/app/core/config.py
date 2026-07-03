from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "local"
    app_name: str = "AI Resume Platform"
    api_prefix: str = "/api"

    database_url: str
    redis_url: str

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    upload_dir: str = "/app/uploads"
    max_upload_size_mb: int = 10

    # Provider selection (local dev vs AWS). Giống pattern AI factory.
    auth_provider: str = "local"      # local | cognito
    storage_provider: str = "local"   # local | s3
    queue_provider: str = "celery"    # celery | sqs

    # AWS chung
    aws_region: str = "ap-southeast-1"

    # S3
    s3_bucket: str | None = None
    presigned_url_expiry: int = 900   # giây (15 phút)

    # SQS
    sqs_queue_url: str | None = None

    # Cognito (verify-only)
    cognito_user_pool_id: str | None = None
    cognito_client_id: str | None = None

    ai_provider: str = "mock"
    ai_model: str = "mock-v1"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_model: str = "gemini-2.5-flash"
    max_ai_text_chars: int = 12000
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.1"
    ai_timeout_seconds: int = 30

    ocr_languages: str = "vie+eng"
    pdf_ocr_dpi: int = 200
    max_ocr_pages: int = 10

    admin_email: str = "admin@example.com"
    admin_password: str = "AdminPassword123"
    admin_full_name: str = "Local Admin"

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
