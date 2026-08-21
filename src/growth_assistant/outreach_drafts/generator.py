from typing import Protocol

from .models import OutreachDrafts, OutreachDraftsRequest


class OutreachDraftsGenerationError(Exception):
    """Raised when a generator cannot produce valid outreach drafts."""


class OutreachDraftsGenerator(Protocol):
    def generate(self, request: OutreachDraftsRequest) -> OutreachDrafts: ...
