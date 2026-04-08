from pydantic import BaseModel
from typing import Optional


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    reply: str


class PlanTripRequest(BaseModel):
    destination: str
    start_date: str  # ISO format: YYYY-MM-DD
    end_date: str    # ISO format: YYYY-MM-DD
    party_size: Optional[int] = 2
    transport_mode: Optional[str] = "car"  # car, transit, walking
    activity_level: Optional[str] = "moderate"  # relaxed, moderate, active
    interests: Optional[list[str]] = None
    budget: Optional[str] = "mid-range"  # budget, mid-range, luxury
    dietary_needs: Optional[str] = None


class PlanTripResponse(BaseModel):
    itinerary: str
    destination: str
    duration_days: int
    weather_summary: Optional[str] = None
