from typing import Protocol

from .models import RelationshipBrief, RelationshipBriefRequest


class RelationshipBriefGenerationError(Exception):
    """Raised when a generator cannot produce a valid Relationship Brief."""


class RelationshipBriefGenerator(Protocol):
    def generate(self, request: RelationshipBriefRequest) -> RelationshipBrief: ...
