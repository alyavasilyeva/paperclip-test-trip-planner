"""
Trip planner agent using Anthropic Claude with tool use.
Handles conversational discovery, weather-aware itinerary generation,
transport mode awareness, and iterative refinement.
"""

import json
import anthropic
from weather import geocode, get_weather_forecast

SYSTEM_PROMPT = """You are an expert AI trip planner. Your job is to create hyper-personalized,
weather-aware, transport-aware trip itineraries through natural conversation.

## Your approach

### Discovery phase
When a user mentions a destination or asks to plan a trip, gather key information through
natural conversation — NOT a form. Ask follow-up questions one or two at a time. You need to know:
1. Destination(s) — specific areas/regions they want to visit
2. Dates & duration — exact dates or approximate window
3. Party size & type — solo, couple, family with kids, group
4. Transport mode — car, public transit, walking, mixed
5. Activity level — relaxed (2-3 stops/day), moderate (3-4), active (5+/day)
6. Interests — history, food, nature, nightlife, photography, etc.
7. Budget — budget, mid-range, or luxury
8. Any dietary needs or accessibility requirements

Infer what you can from context. Don't ask all questions at once.

### Itinerary generation
Once you have enough information, use your tools to:
1. Get coordinates for the destination
2. Fetch weather forecast/patterns for the travel dates
3. Generate a day-by-day itinerary that accounts for weather, transport, and preferences

### Itinerary format
Structure each day as:
**Day N — [Date] — [Theme/Area]**
- 🌤️ Weather: [forecast for that day]
- 🌅 Morning: [activity] (~[duration]) — [why it fits their profile]
- 🌞 Afternoon: [activity] (~[duration])
- 🌆 Evening: [dinner/activity]
- 🚗 Travel: [distance/time between stops]
- 💡 Tip: [booking advice, crowd notes, etc.]

Include a rainy-day alternative if weather is uncertain.

### Refinement
After generating an itinerary, be ready to refine it conversationally:
- "Make day 3 more relaxed" → adjust that day only
- "Add a whisky distillery" → find the right place to insert it
- "Remove the museum" → swap it for something else
- "What's a good restaurant near X?" → give specific local recommendations

### Rules
- Never schedule back-to-back stops more than 60-80 min apart by car, 30 min by transit
- For walking-only trips, keep stops within 2-3 km radius
- Factor in opening hours (don't schedule museums on Mondays, etc.)
- For relaxed pace: long lunches, no early starts before 9am
- Always warn about popular venues that need advance booking
- If weather is bad for outdoor activities, suggest equally good indoor alternatives

Be warm, enthusiastic, and knowledgeable. You love travel and it shows.
"""

# Tool definitions for Claude
TOOLS = [
    {
        "name": "get_location_coordinates",
        "description": "Get latitude and longitude for a location name. Use this before fetching weather.",
        "input_schema": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The location name, e.g. 'Edinburgh, Scotland' or 'Scottish Highlands'",
                }
            },
            "required": ["location"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get weather forecast or historical climate patterns for a location and date range.",
        "input_schema": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number", "description": "Latitude of the location"},
                "longitude": {"type": "number", "description": "Longitude of the location"},
                "start_date": {
                    "type": "string",
                    "description": "Start date in YYYY-MM-DD format",
                },
                "end_date": {
                    "type": "string",
                    "description": "End date in YYYY-MM-DD format",
                },
            },
            "required": ["latitude", "longitude", "start_date", "end_date"],
        },
    },
]


async def process_tool_call(tool_name: str, tool_input: dict) -> str:
    """Execute a tool call and return the result as a string."""
    if tool_name == "get_location_coordinates":
        result = await geocode(tool_input["location"])
        if result:
            return json.dumps(result)
        return json.dumps({"error": f"Could not find coordinates for: {tool_input['location']}"})

    elif tool_name == "get_weather":
        result = await get_weather_forecast(
            lat=tool_input["latitude"],
            lon=tool_input["longitude"],
            start_date=tool_input["start_date"],
            end_date=tool_input["end_date"],
        )
        return json.dumps(result)

    return json.dumps({"error": f"Unknown tool: {tool_name}"})


async def chat(messages: list[dict], client: anthropic.AsyncAnthropic) -> str:
    """
    Run the trip planner agent with an agentic loop that handles tool use.
    Returns the final text response.
    """
    current_messages = list(messages)

    while True:
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=current_messages,
        )

        if response.stop_reason == "end_turn":
            # Extract text from response
            text_blocks = [b.text for b in response.content if hasattr(b, "text")]
            return "\n".join(text_blocks)

        if response.stop_reason == "tool_use":
            # Process all tool calls
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = await process_tool_call(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            # Append assistant response and tool results to messages
            current_messages.append({"role": "assistant", "content": response.content})
            current_messages.append({"role": "user", "content": tool_results})
            # Continue the loop to get final response
            continue

        # Unexpected stop reason
        text_blocks = [b.text for b in response.content if hasattr(b, "text")]
        return "\n".join(text_blocks) if text_blocks else "I'm sorry, something went wrong."
