"""FE와 BE의 enum 값이 어긋나지 않았는지 확인한다.

10_FOLDER_STRUCTURE의 "공유 enum" 항목에 따라 두 쪽 값이 같아야 한다.
FE는 JS 객체이므로 정규식으로 값만 추출해 비교한다.
"""

import re
from pathlib import Path

import pytest

from app.core.enums import (
    CaseStatus,
    JobStatus,
    JobType,
    RiskLevel,
    UploadStatus,
    UserRole,
    ViewType,
)

FE_ENUMS_PATH = (
    Path(__file__).resolve().parents[3] / "FE" / "src" / "constants" / "enums.js"
)

_ENUM_BLOCK = re.compile(r"export const (\w+) = \{(.*?)\};", re.DOTALL)
_ENTRY = re.compile(r'(\w+)\s*:\s*"([^"]+)"')


def _parse_fe_enums() -> dict[str, dict[str, str]]:
    source = FE_ENUMS_PATH.read_text(encoding="utf-8")
    return {
        name: dict(_ENTRY.findall(body)) for name, body in _ENUM_BLOCK.findall(source)
    }


@pytest.fixture(scope="module")
def fe_enums() -> dict[str, dict[str, str]]:
    if not FE_ENUMS_PATH.exists():
        pytest.skip(f"FE enums not found at {FE_ENUMS_PATH}")
    return _parse_fe_enums()


@pytest.mark.parametrize(
    "name,enum_cls",
    [
        ("UserRole", UserRole),
        ("ViewType", ViewType),
        ("CaseStatus", CaseStatus),
        ("UploadStatus", UploadStatus),
        ("JobStatus", JobStatus),
        ("JobType", JobType),
        ("RiskLevel", RiskLevel),
    ],
)
def test_enum_values_match_frontend(fe_enums, name, enum_cls):
    assert name in fe_enums, f"{name} is missing from FE enums.js"

    backend = {member.name: member.value for member in enum_cls}
    assert fe_enums[name] == backend
