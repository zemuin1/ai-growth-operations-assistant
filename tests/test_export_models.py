from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError
from test_review_models import package

from growth_assistant.exports.models import CRMExport, ExportStatus


def valid_export():  # type: ignore[no-untyped-def]
    snapshot = package()
    return CRMExport(
        export_id=uuid4(),
        review_id=uuid4(),
        lead_id=snapshot.lead.id,
        provider="mock_crm",
        exported_at=datetime.now(UTC),
        status=ExportStatus.EXPORTED,
        package_snapshot=snapshot,
    )


def test_export_accepts_complete_valid_model() -> None:
    export = valid_export()

    assert export.provider == "mock_crm"
    assert export.status is ExportStatus.EXPORTED


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"provider": "  "}, "provider must be nonblank"),
        ({"lead_id": uuid4()}, "package snapshot lead id"),
        ({"exported_at": datetime.now(UTC).replace(tzinfo=None)}, "timezone-aware"),
    ],
)
def test_export_rejects_invalid_values(
    changes: dict[str, object],
    message: str,
) -> None:
    values = valid_export().model_dump()
    values.update(changes)

    with pytest.raises(ValidationError, match=message):
        CRMExport.model_validate(values)


def test_export_rejects_unknown_fields() -> None:
    values = valid_export().model_dump()
    values["secret_path"] = "/private/export.json"

    with pytest.raises(ValidationError):
        CRMExport.model_validate(values)
