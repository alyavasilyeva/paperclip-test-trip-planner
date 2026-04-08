# Trip Planner MVP

AI-powered conversational trip planning service built with FastAPI and Claude.

## Features

- **Conversational discovery** — Claude gathers preferences through natural dialogue
- **Weather-aware itineraries** — real forecast data via Open-Meteo (no API key needed)
- **Transport-mode aware** — car, transit, or walking — distances and clustering adapt
- **Day-by-day itinerary** with morning/afternoon/evening structure and rainy-day alternatives
- **Conversational refinement** — refine any part of the itinerary iteratively
- **Web chat interface** — clean dark-mode chat UI
- **Structured `/api/plan-trip` endpoint** — for programmatic/CLI usage

## Quick Start

### 1. Set up the backend

```bash
cd backend
cp .env.example .env
# Edit .env and set your ANTHROPIC_API_KEY

pip install -r requirements.txt
python main.py
```

The server starts at http://localhost:8000

### 2. Open the web chat

Navigate to http://localhost:8000 in your browser.

## API Reference

### `POST /api/sessions`
Create a new conversation session.
```json
{ "session_id": "uuid" }
```

### `POST /api/chat`
Send a message and get a reply.
```json
// Request
{ "session_id": "uuid", "message": "Plan a trip to Scotland" }

// Response
{ "session_id": "uuid", "reply": "..." }
```

### `POST /api/plan-trip`
Structured one-shot trip planning.
```json
// Request
{
  "destination": "Edinburgh, Scotland",
  "start_date": "2025-07-10",
  "end_date": "2025-07-17",
  "party_size": 2,
  "transport_mode": "car",
  "activity_level": "moderate",
  "interests": ["history", "food", "nature"],
  "budget": "mid-range"
}
```

### `GET /api/sessions/{session_id}`
Get session history (all messages).

### `GET /health`
Health check.

## Tech Stack

- **Backend**: FastAPI + uvicorn
- **LLM**: Anthropic Claude (claude-haiku-4-5 for speed, easily swappable)
- **Weather**: Open-Meteo (free, no key required) + Nominatim geocoding
- **Frontend**: Vanilla HTML/CSS/JS (zero dependencies)
- **Session storage**: In-memory (Redis/DB upgrade path for production)
