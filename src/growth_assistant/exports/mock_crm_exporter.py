import json
from pathlib import Path

from .exporter import CRMExporterError, ExportReceipt
from .models import CRMExport


class MockCRMExporter:
    provider = "mock_crm"

    def __init__(self, export_directory: str | Path) -> None:
        self._export_directory = Path(export_directory)

    def export(self, export: CRMExport) -> ExportReceipt:
        destination = self._export_directory / self.provider
        file_location = destination / f"{export.export_id}.json"
        temporary_location = destination / f".{export.export_id}.tmp"
        try:
            destination.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(
                export.model_dump(mode="json"),
                indent=2,
                sort_keys=True,
            )
            temporary_location.write_text(f"{payload}\n", encoding="utf-8")
            temporary_location.replace(file_location)
        except (OSError, TypeError, ValueError) as error:
            raise CRMExporterError from error
        return ExportReceipt(provider=self.provider, file_location=file_location)
