from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .models import CRMExport


class CRMExporterError(Exception):
    """Raised when an export adapter cannot complete an export."""


@dataclass(frozen=True)
class ExportReceipt:
    provider: str
    file_location: Path


class CRMExporter(Protocol):
    provider: str

    def export(self, export: CRMExport) -> ExportReceipt: ...
