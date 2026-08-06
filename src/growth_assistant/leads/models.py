from pydantic import BaseModel, EmailStr
from typing import Optional


class LeadCreate(BaseModel):
    first_name: str
    last_name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    source: Optional[str] = None
    notes: str


class LeadResponse(LeadCreate):
    id: str