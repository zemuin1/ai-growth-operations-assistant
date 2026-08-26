import json
from pathlib import Path

import pytest
from test_export_models import valid_export

from growth_assistant.exports.exporter import CRMExporterError
from growth_assistant.exports.mock_crm_exporter import MockCRMExporter


def test_mock_exporter_writes_deterministic_structured_json(tmp_path: Path) -> None:
    exporter = MockCRMExporter(tmp_path)
    export = valid_export()

    first = exporter.export(export)
    first_content = first.file_location.read_text(encoding="utf-8")
    second = exporter.export(export)

    assert first.provider == "mock_crm"
    assert first.file_location == tmp_path / "mock_crm" / f"{export.export_id}.json"
    assert second.file_location.read_text(encoding="utf-8") == first_content
    assert json.loads(first_content) == export.model_dump(mode="json")


def test_mock_exporter_wraps_file_failure(tmp_path: Path) -> None:
    blocked_directory = tmp_path / "blocked"
    blocked_directory.write_text("not a directory", encoding="utf-8")

    with pytest.raises(CRMExporterError):
        MockCRMExporter(blocked_directory).export(valid_export())
