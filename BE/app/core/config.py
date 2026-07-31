import json
import os

from dotenv import load_dotenv

load_dotenv()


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

# 허용할 프론트엔드 Origin 목록 (콤마 구분).
# Firebase Hosting 도메인은 배포 후 환경변수로 주입한다.
CORS_ORIGINS = _list_env(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)

DB_HOST = must_env("DB_HOST")
DB_PORT = must_env("DB_PORT")
DB_USER = must_env("DB_USER")
DB_PASSWORD = must_env("DB_PASSWORD")
DB_CHARSET = must_env("DB_CHARSET")

DB_NAME = must_env("DB_NAME")

# Celery broker / result backend
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# --- Firebase ---
FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH")
FIREBASE_STORAGE_BUCKET = os.getenv("FIREBASE_STORAGE_BUCKET")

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


def build_db_url(db_name: str = DB_NAME) -> str:
    return (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{db_name}"
        f"?charset={DB_CHARSET}"
    )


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
