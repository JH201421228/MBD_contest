"""Firebase Admin SDK 초기화 (앱 시작 시 1회)."""

import firebase_admin
from firebase_admin import credentials

from app.core.config import FIREBASE_STORAGE_BUCKET, get_firebase_credentials

_options = {}
if FIREBASE_STORAGE_BUCKET:
    _options["storageBucket"] = FIREBASE_STORAGE_BUCKET

if not firebase_admin._apps:
    cred = credentials.Certificate(get_firebase_credentials())
    firebase_admin.initialize_app(cred, _options)
