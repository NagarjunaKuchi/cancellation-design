# Superset settings for the demo stack. Secrets come from the environment.
import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = "postgresql+psycopg2://superset:%s@postgres:5432/superset" % os.environ["SUPERSET_DB_PASSWORD"]

# Embedded dashboards for the UI (guest tokens are issued by cancellation-service).
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True}
GUEST_ROLE_NAME = "Gamma"                      # TODO: replace with a role limited to the reporting database and chosen dashboards
GUEST_TOKEN_JWT_SECRET = os.environ["GUEST_TOKEN_JWT_SECRET"]
GUEST_TOKEN_JWT_ALGO = "HS256"
GUEST_TOKEN_HEADER_NAME = "X-GuestToken"
GUEST_TOKEN_JWT_EXP_SECONDS = 300

# Allow the UI origin to embed dashboards (demo: plain HTTP, so Talisman is off).
TALISMAN_ENABLED = False
HTTP_HEADERS = {}
ENABLE_CORS = True
CORS_OPTIONS = {"supports_credentials": True, "allow_headers": ["*"], "resources": ["*"], "origins": [os.environ.get("UI_PUBLIC_URL", "http://localhost:4200")]}
WTF_CSRF_ENABLED = True
