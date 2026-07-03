# Worker

Celery worker source for background CV/JD analysis jobs.

The worker reuses backend domain modules (`app/*`) inside the Docker image and keeps the task entrypoint in this folder.
