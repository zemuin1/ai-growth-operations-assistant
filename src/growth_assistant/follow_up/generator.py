from typing import Protocol

from .models import FollowUpPlan, FollowUpPlanRequest


class FollowUpPlanGenerationError(Exception):
    """Raised when a generator cannot produce a valid follow-up plan."""


class FollowUpPlanGenerator(Protocol):
    def generate(self, request: FollowUpPlanRequest) -> FollowUpPlan: ...
