import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from growth_assistant.leads.models import LeadResponse


class RelationshipBriefRequest(BaseModel):
    lead: LeadResponse


class RelationshipBrief(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    summary: str = Field(min_length=1, max_length=600)
    known_facts: list[str] = Field(max_length=10)
    missing_information: list[str] = Field(max_length=8)
    tags: list[str] = Field(max_length=10)

    @field_validator("summary")
    @classmethod
    def require_one_to_three_sentences(cls, value: str) -> str:
        sentences = [part for part in re.split(r"(?<=[.!?])\s+", value) if part]
        if not 1 <= len(sentences) <= 3:
            raise ValueError("summary must contain between 1 and 3 sentences")
        return value

    @field_validator("known_facts", "missing_information", "tags")
    @classmethod
    def trim_and_reject_blank_items(cls, value: list[str]) -> list[str]:
        trimmed = [item.strip() for item in value]
        if any(not item for item in trimmed):
            raise ValueError("list items must not be blank")
        return trimmed

    @field_validator("tags")
    @classmethod
    def deduplicate_tags(cls, value: list[str]) -> list[str]:
        unique_tags: list[str] = []
        seen: set[str] = set()
        for tag in value:
            normalized = re.sub(r"[^a-z0-9]", "", tag.casefold())
            if normalized not in seen:
                seen.add(normalized)
                unique_tags.append(tag)
        return unique_tags
