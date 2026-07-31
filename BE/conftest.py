"""테스트 실행 환경 고정.

pytest는 rootdir의 conftest.py를 app 패키지보다 먼저 import 하므로,
여기서 환경변수를 세팅해 두면 app.core.config가 이 값을 읽는다.
(python-dotenv의 load_dotenv는 기존 환경변수를 덮어쓰지 않는다.)

이렇게 하지 않으면 개발자의 로컬 .env 설정에 따라 권한 테스트 결과가 달라지고,
Firebase 자격증명이 없는 CI에서는 아예 기동되지 않는다.
"""

import os

os.environ.setdefault("APP_ENV", "test")

# 외부 의존성을 쓰지 않는 조합으로 강제한다.
os.environ["AUTH_MODE"] = "dev"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["MEDIA_PROBE"] = "mock"
os.environ["SEGMENTATION_PROVIDER"] = "mock"
os.environ["VLM_PROVIDER"] = "mock"

# 신규 사용자가 자동으로 ADMIN이 되지 않도록 한다.
os.environ["DEV_USER_ROLE"] = "RESEARCHER"

# app.db.session이 만드는 엔진은 테스트에서 쓰지 않지만, config 로딩은 통과해야 한다.
os.environ.setdefault("DATABASE_URL", "sqlite:///./var/test-config.db")

os.environ["CELERY_TASK_ALWAYS_EAGER"] = "false"
