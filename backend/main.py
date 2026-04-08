"""
Trip Planner MVP — FastAPI Backend

Endpoints:
  POST /api/sessions          — create a new conversation session
  POST /api/chat              — send a message, get a reply
  GET  /api/sessions/{id}     — get session history
  POST /api/plan-trip         — structured one-shot trip planning endpoint
  GET  /health                — health check
"""

import os
import uuid
from contextlib import asynccontextmanager
from typing import Optional

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import db
from agent import chat
from models import ChatRequest, ChatResponse, PlanTripRequest, PlanTripResponse
from weather import geocode, get_weather_forecast

load_dotenv()

anthropic_client: Optional[anthropic.AsyncAnthropic] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global anthropic_client
    db.init_db()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY environment variable not set")
    anthropic_client = anthropic.AsyncAnthropic(api_key=api_key)
    yield
    await anthropic_client.close()


app = FastAPI(
    title="Trip Planner API",
    description="AI-powered conversational trip planning service",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "trip-planner"}


@app.post("/api/sessions")
async def create_session():
    session_id = str(uuid.uuid4())
    db.create_session(session_id)
    return {"session_id": session_id}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    if not db.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "messages": db.get_messages(session_id)}


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if not db.session_exists(req.session_id):
        raise HTTPException(status_code=404, detail="Session not found. Create a session first.")

    # Append user message
    db.append_message(req.session_id, {"role": "user", "content": req.message})

    # Get agent response
    messages = db.get_messages(req.session_id)
    reply = await chat(messages, anthropic_client)

    # Append assistant response
    db.append_message(req.session_id, {"role": "assistant", "content": reply})

    return ChatResponse(session_id=req.session_id, reply=reply)


@app.get("/api/sessions/{session_id}/export")
async def export_session(session_id: str):
    messages = db.get_messages(session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assistant_texts = [m["content"] for m in messages if m["role"] == "assistant"]
    body = "\n\n---\n\n".join(assistant_texts)
    return Response(
        content=body,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=itinerary.txt"},
    )


@app.post("/api/plan-trip", response_model=PlanTripResponse)
async def plan_trip(req: PlanTripRequest):
    """
    Structured one-shot trip planning endpoint.
    Useful for programmatic/CLI usage without a session.
    """
    # Build a single comprehensive user message
    interests_str = ", ".join(req.interests) if req.interests else "general sightseeing"
    user_message = (
        f"Plan a trip to {req.destination} from {req.start_date} to {req.end_date}. "
        f"Party: {req.party_size} people. Transport: {req.transport_mode}. "
        f"Activity level: {req.activity_level}. Budget: {req.budget}. "
        f"Interests: {interests_str}."
    )
    if req.dietary_needs:
        user_message += f" Dietary needs: {req.dietary_needs}."

    messages = [{"role": "user", "content": user_message}]
    itinerary = await chat(messages, anthropic_client)

    # Get weather summary separately for the response metadata
    coords = await geocode(req.destination)
    weather_summary = None
    if coords:
        weather = await get_weather_forecast(
            lat=coords["lat"],
            lon=coords["lon"],
            start_date=req.start_date,
            end_date=req.end_date,
        )
        weather_summary = weather.get("summary")

    from datetime import datetime
    start = datetime.strptime(req.start_date, "%Y-%m-%d")
    end = datetime.strptime(req.end_date, "%Y-%m-%d")
    duration_days = (end - start).days + 1

    return PlanTripResponse(
        itinerary=itinerary,
        destination=req.destination,
        duration_days=duration_days,
        weather_summary=weather_summary,
    )


# Serve frontend static files
frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_dir, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
