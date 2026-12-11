"""Pydantic request and response schemas for CampusFind AI."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)
    department: str = Field(default="CSE", max_length=60)
    campus_id: str = Field(default="", max_length=32)


class UserLogin(BaseModel):
    email: str
    password: str


class DemoSwitchRequest(BaseModel):
    role: Literal["student", "security_staff", "admin"]


class UserPublic(BaseModel):
    id: int
    name: str
    email: str
    role: str
    department: str
    campus_id: str


class ItemCreate(BaseModel):
    type: Literal["lost", "found"]
    title: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=4, max_length=1000)
    category: str = Field(..., min_length=2, max_length=60)
    zone_id: str = Field(..., min_length=2, max_length=60)
    location_detail: str = Field(default="", max_length=140)
    color: str = Field(default="", max_length=40)
    brand: str = Field(default="", max_length=60)
    tags: str = Field(default="", max_length=200)
    event_date: str = Field(default="")
    verification_question: str = Field(default="", max_length=200)
    contact_hint: str = Field(default="", max_length=120)


class ItemStatusUpdate(BaseModel):
    status: Literal["open", "matched", "claimed", "returned", "archived"]


class ClaimCreate(BaseModel):
    item_id: int
    matched_item_id: int | None = None
    verification_answer: str = Field(..., min_length=3, max_length=500)
    proof_note: str = Field(default="", max_length=500)


class ClaimDecision(BaseModel):
    status: Literal["approved", "rejected", "handed_over"]
    reviewer_note: str = Field(default="", max_length=300)
