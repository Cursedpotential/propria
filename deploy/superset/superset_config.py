import os


class Config:
    # Use EXISTING Postgres (shared with Authentik on infra-network)
    SQLALCHEMY_DATABASE_URI = f"postgresql+psycopg2://superset:{os.environ.get('SUPERSET_DB_PASSWORD')}@postgresql:5432/superset"

    # No Redis - use in-memory cache (single container only)
    CACHE_CONFIG = {
        "CACHE_TYPE": "SimpleCache",
        "CACHE_DEFAULT_TIMEOUT": 300,
    }

    # Disable Celery entirely (no async queries, reports, thumbnails)
    CELERY_CONFIG = {}

    FEATURE_FLAGS = {
        "DASHBOARD_NATIVE_FILTERS": True,
        "DASHBOARD_CROSS_FILTERS": True,
        "DASHBOARD_RBAC": True,
        "ENABLE_TEMPLATE_PROCESSING": True,
        "ALERT_REPORTS": False,
        "THUMBNAILS": False,
        "EMBEDDED_SUPERSET": True,
    }

    SECRET_KEY = os.environ.get("SUPERSET_SECRET_KEY")
    WTF_CSRF_ENABLED = True
    TALISMAN_ENABLED = False
    PERMANENT_SESSION_LIFETIME = 1800
    FAB_API_SWAGGER_UI = True
    FAB_API_EXPANSION = "list"
    EMBEDDED_SUPERSET = True
    EMBEDDED_SUPERSET_ALLOWED_DOMAINS = ["*"]
    ENABLE_CORS = True
    CORS_OPTIONS = {
        "supports_credentials": True,
        "allow_headers": ["Content-Type", "Authorization", "X-CSRFToken"],
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    }
