import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]


def must_env(key: str) -> str:
    v = os.getenv(key)

    if not v:
        raise RuntimeError(f"Missing env: {key}")

    return v


def _int_env(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _bool_env(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _list_env(key: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(key, default).split(",") if item.strip()]


APP_ENV = os.getenv("APP_ENV", "local")
IS_LOCAL = APP_ENV.lower() in {"local", "dev", "development", "test"}

# 허용할 프론트엔드 Origin 목록 (콤마 구분).
# Firebase Hosting 도메인은 배포 후 환경변수로 주입한다.
CORS_ORIGINS = _list_env(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)

# 로컬에서는 Vite가 5173이 점유되면 5174, 5175...로 옮겨가므로
# 포트를 고정하지 않고 정규식으로 허용할 수 있게 한다. 프로덕션에서는 비워 둔다.
CORS_ORIGIN_REGEX = os.getenv("CORS_ORIGIN_REGEX") or None

# --- 모드 스위치 ---
# firebase: 실제 Firebase Auth ID Token 검증 (프로덕션)
# dev:      토큰 검증 없이 고정 사용자로 로그인 (로컬 전용)
AUTH_MODE = os.getenv("AUTH_MODE", "firebase").lower()

# firebase: Firebase Storage
# local:    로컬 파일시스템 (로컬 전용)
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "firebase").lower()

# ffprobe: 실제 ffmpeg 사용
# mock:    고정 metadata 반환 (ffmpeg 미설치 환경)
MEDIA_PROBE = os.getenv("MEDIA_PROBE", "ffprobe").lower()

# 안전장치: 로컬이 아닌 환경에서 dev 모드가 켜지면 기동을 거부한다.
if not IS_LOCAL:
    if AUTH_MODE == "dev":
        raise RuntimeError("AUTH_MODE=dev is only allowed when APP_ENV is local.")
    if STORAGE_BACKEND == "local":
        raise RuntimeError("STORAGE_BACKEND=local is only allowed when APP_ENV is local.")

DEV_MODE = IS_LOCAL and AUTH_MODE == "dev"

# dev 모드에서 자동 로그인되는 사용자
DEV_USER_UID = os.getenv("DEV_USER_UID", "dev-researcher")
DEV_USER_EMAIL = os.getenv("DEV_USER_EMAIL", "researcher@localhost")
DEV_USER_NAME = os.getenv("DEV_USER_NAME", "로컬 연구자")
DEV_USER_ROLE = os.getenv("DEV_USER_ROLE", "ADMIN")

# --- Database ---
# DATABASE_URL이 있으면 그대로 사용한다 (로컬 SQLite 등).
# 없으면 DB_* 조합으로 MariaDB URL을 만든다.
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    DB_HOST = must_env("DB_HOST")
    DB_PORT = must_env("DB_PORT")
    DB_USER = must_env("DB_USER")
    DB_PASSWORD = must_env("DB_PASSWORD")
    DB_CHARSET = must_env("DB_CHARSET")
    DB_NAME = must_env("DB_NAME")
else:
    DB_HOST = os.getenv("DB_HOST", "")
    DB_PORT = os.getenv("DB_PORT", "")
    DB_USER = os.getenv("DB_USER", "")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_CHARSET = os.getenv("DB_CHARSET", "utf8mb4")
    DB_NAME = os.getenv("DB_NAME", "")

# Celery broker / result backend
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Redis 없이 돌릴 때 task를 호출 즉시 인라인 실행한다 (로컬 전용).
CELERY_TASK_ALWAYS_EAGER = _bool_env("CELERY_TASK_ALWAYS_EAGER", False)

# --- Firebase ---
FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH")
FIREBASE_STORAGE_BUCKET = os.getenv("FIREBASE_STORAGE_BUCKET")

# --- 로컬 저장소 ---
LOCAL_STORAGE_DIR = os.getenv("LOCAL_STORAGE_DIR", str(BASE_DIR / "var" / "storage"))
# 로컬 저장소 객체를 내려받는 경로.
# dev 라우터는 api_router(prefix=/api) 아래에 마운트되므로 /api가 포함되어야 한다.
LOCAL_STORAGE_URL_PREFIX = os.getenv("LOCAL_STORAGE_URL_PREFIX", "/api/dev/storage")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")

# --- Upload ---
MAX_UPLOAD_BYTES = _int_env("MAX_UPLOAD_BYTES", 2 * 1024 * 1024 * 1024)
SIGNED_URL_EXPIRE_SECONDS = _int_env("SIGNED_URL_EXPIRE_SECONDS", 900)

ALLOWED_VIDEO_CONTENT_TYPES = _list_env(
    "ALLOWED_VIDEO_CONTENT_TYPES",
    "video/mp4,video/x-msvideo,video/avi",
)
ALLOWED_VIDEO_EXTENSIONS = _list_env("ALLOWED_VIDEO_EXTENSIONS", "mp4,avi")

# --- 원격 추론: NPU (LV segmentation) ---
SEGMENTATION_PROVIDER = os.getenv("SEGMENTATION_PROVIDER", "mock")
NPU_ENDPOINT = os.getenv("NPU_ENDPOINT")
NPU_ENDPOINT_ALIAS = os.getenv("NPU_ENDPOINT_ALIAS", "local-mock")
NPU_API_TOKEN = os.getenv("NPU_API_TOKEN")
NPU_REMOTE_MODEL_ID = os.getenv("NPU_REMOTE_MODEL_ID", "lvseg-unet-v1")
NPU_BATCH_SIZE = _int_env("NPU_BATCH_SIZE", 16)
NPU_TIMEOUT_SECONDS = _int_env("NPU_TIMEOUT_SECONDS", 30)
NPU_MAX_RETRIES = _int_env("NPU_MAX_RETRIES", 3)
NPU_RETRY_BACKOFF_SECONDS = _int_env("NPU_RETRY_BACKOFF_SECONDS", 2)
NPU_HEALTH_CACHE_SECONDS = _int_env("NPU_HEALTH_CACHE_SECONDS", 60)
NPU_CA_BUNDLE = os.getenv("NPU_CA_BUNDLE")

# --- 원격 추론: 외부 VLM ---
VLM_PROVIDER = os.getenv("VLM_PROVIDER", "mock")
VLM_API_BASE = os.getenv("VLM_API_BASE", "https://api.anthropic.com")
VLM_API_KEY = os.getenv("VLM_API_KEY")
VLM_MODEL = os.getenv("VLM_MODEL", "claude-opus-5")
VLM_PROMPT_DIR = os.getenv("VLM_PROMPT_DIR", "./prompts")
VLM_PROMPT_VERSION = os.getenv("VLM_PROMPT_VERSION", "echomi-a4c-v1")
VLM_TEMPERATURE = float(os.getenv("VLM_TEMPERATURE", "0"))
VLM_MAX_OUTPUT_TOKENS = _int_env("VLM_MAX_OUTPUT_TOKENS", 1500)
VLM_TIMEOUT_SECONDS = _int_env("VLM_TIMEOUT_SECONDS", 60)
VLM_MAX_RETRIES = _int_env("VLM_MAX_RETRIES", 3)
VLM_RETRY_BACKOFF_SECONDS = _int_env("VLM_RETRY_BACKOFF_SECONDS", 2)
VLM_MAX_IMAGES = _int_env("VLM_MAX_IMAGES", 8)
VLM_IMAGE_MAX_EDGE_PX = _int_env("VLM_IMAGE_MAX_EDGE_PX", 512)
VLM_HEALTH_CACHE_SECONDS = _int_env("VLM_HEALTH_CACHE_SECONDS", 60)
VLM_REQUIRE_ZERO_RETENTION = _bool_env("VLM_REQUIRE_ZERO_RETENTION", True)

# --- 미디어 처리 ---
FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = os.getenv("FFPROBE_BIN", "ffprobe")


def build_db_url(db_name: str | None = None) -> str:
    if DATABASE_URL and db_name is None:
        return DATABASE_URL
    target = db_name or DB_NAME
    return (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{target}"
        f"?charset={DB_CHARSET}"
    )


def firebase_enabled() -> bool:
    """Firebase Admin SDK 초기화가 필요한지."""
    return AUTH_MODE == "firebase" or STORAGE_BACKEND == "firebase"


# Firebase 설정
def get_firebase_credentials():
    """
    Firebase 인증 정보를 가져옵니다.
    환경변수 FIREBASE_CREDENTIALS_JSON이 있으면 JSON 문자열을 파싱하고,
    없으면 FIREBASE_CREDENTIALS_PATH에서 파일 경로를 읽습니다.
    """
    # 환경변수에서 JSON 문자열로 제공되는 경우 (Cloudtype 등)
    firebase_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
    if firebase_json:
        try:
            return json.loads(firebase_json)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid FIREBASE_CREDENTIALS_JSON: {e}")

    # 파일 경로로 제공되는 경우 (로컬 개발)
    firebase_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
    if firebase_path:
        if not os.path.exists(firebase_path):
            raise RuntimeError(f"Firebase credentials file not found: {firebase_path}")
        with open(firebase_path, "r", encoding="utf-8") as f:
            return json.load(f)

    raise RuntimeError(
        "Firebase credentials not found. "
        "Set either FIREBASE_CREDENTIALS_JSON or FIREBASE_CREDENTIALS_PATH"
    )
