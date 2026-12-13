import os

# Keep unit tests independent of developer settings and external services.
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL="postgresql+psycopg://localhost/stockpilot_test",
    CORS_ORIGINS='["http://localhost:3000","http://127.0.0.1:3000"]',
    SUPABASE_URL="https://project.example.test",
    SUPABASE_JWT_AUDIENCE="authenticated",
    LOG_LEVEL="INFO",
)
