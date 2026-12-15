#!/usr/bin/env python3
"""
Task 3: State Management
Learn how to use session.state for structured key-value storage.

State allows you to store structured, machine-readable data:
- User preferences
- Trip details
- Budget information
"""

import os
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner

# Connect to LiteLLM proxy
model = LiteLlm(
    model="openai/gemini-2.5-flash",
    api_key="sk-adk-lab-123",
    api_base="http://localhost:4000"
)

# Create agent with state-aware instruction
root_agent = LlmAgent(
    name="travel_assistant",
    model=model,
    instruction="""You are a helpful travel assistant for TravelWise.

When users provide information, store it in your state:
- destination: Where they want to go
- budget: Their travel budget
- travel_dates: When they want to travel

Use stored state to provide personalized recommendations."""
)

# Session service for memory
session_service = InMemorySessionService()

# Runner connects agent and session
runner = Runner(
    agent=root_agent,
    app_name="travel_assistant",
    session_service=session_service
)


def store_preference(session, key: str, value: str) -> str:
    """Store a preference in session state.
    
    Args:
        session: The active session
        key: Preference name (destination, budget, etc.)
        value: Preference value
    
    Returns:
        Confirmation message
    """
    # TODO: Access session state and store the value
    session.___[key] = value                  # TODO 1: Use "state"
    return f"Stored: {key} = {value}"


def get_preference(session, key: str) -> str:
    """Get a preference from session state.
    
    Args:
        session: The active session
        key: Preference name to retrieve
    
    Returns:
        The stored value or "Not set"
    """
    # TODO: Access session state and get the value
    return session.___.get(key, "Not set")    # TODO 2: Use "state"


def show_all_preferences(session) -> dict:
    """Show all stored preferences.
    
    Args:
        session: The active session
    
    Returns:
        Dictionary of all preferences
    """
    # TODO: Return the full state dictionary
    return dict(session.___)                  # TODO 3: Use "state"


# Create marker file
os.makedirs("/root/markers", exist_ok=True)
with open("/root/markers/task3_complete.txt", "w") as f:
    f.write("TASK3_COMPLETE\n")
print("[OK] Task 3: State management loaded!")
