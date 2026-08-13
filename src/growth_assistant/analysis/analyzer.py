from typing import Protocol

from .models import LeadAnalysis, LeadAnalysisRequest


class LeadAnalyzer(Protocol):
    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis: ...
