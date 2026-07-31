"""Firebase Admin SDK 초기화 (앱 시작 시 1회).

AUTH_MODE=dev + STORAGE_BACKEND=local 인 로컬 개발에서는 Firebase 자격증명이
없어도 기동되어야 하므로, 필요한 경우에만 초기화한다.
"""

import firebase_admin
from firebase_admin import credentials

from app.core.config import (
    FIREBASE_STORAGE_BUCKET,
    firebase_enabled,
    get_firebase_credentials,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


def init_firebase() -> bool:
    if not firebase_enabled():
        logger.info("Firebase is disabled (AUTH_MODE=dev, STORAGE_BACKEND=local).")
        return False

    if firebase_admin._apps:
        return True

    options = {}
    if FIREBASE_STORAGE_BUCKET:
        options["storageBucket"] = FIREBASE_STORAGE_BUCKET

    cred = credentials.Certificate(get_firebase_credentials())
    firebase_admin.initialize_app(cred, options)
    logger.info("Firebase Admin SDK initialised.")
    return True


initialized = init_firebase()
