from typing import Protocol

from .models import LeadAnalysis, LeadAnalysisRequest


class LeadAnalysisError(Exception):
    """Raised when a lead analyzer cannot produce a valid analysis."""


class LeadAnalyzer(Protocol):
    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis: ...
