#!/usr/bin/env python3
"""
Task 2: Add Session Memory
Learn how to enable conversation memory for multi-turn interactions.

The Memory Stack:
- Session: Container for a conversation thread
- State: Key-value data within a session
- SessionService: Manages session lifecycle

Why Session Memory Matters in ADK:
Without memory, agents are stateless - each message is independent.
The agent forgets everything after each response. Session memory
enables the agent to remember context across conversation turns.
"""

import os
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

# TODO: Import session components
from google.adk.sessions import ___    # TODO 1: Use "InMemorySessionService"
from google.adk.runners import ___     # TODO 2: Use "Runner"

# Connect to LiteLLM proxy
model = LiteLlm(
    model="openai/gemini-2.5-flash",
    api_key="sk-adk-lab-123",
    api_base="http://localhost:4000"
)

# Create agent (Task 1 values pre-filled)
root_agent = LlmAgent(
    name="travel_assistant",
    model=model,
    instruction="You are a helpful travel assistant for TravelWise. Help customers plan trips and remember their preferences throughout the conversation. When they mention a destination, remember it for follow-up questions."
)

# Configure session memory
session_service = ___              # TODO 3: Use "InMemorySessionService()"

runner = Runner(
    agent=root_agent,
    app_name="travel_assistant",
    session_service=___            # TODO 4: Use "session_service"
)

# Create marker file when agent is loaded
os.makedirs("/root/markers", exist_ok=True)
with open("/root/markers/task2_complete.txt", "w") as f:
    f.write("TASK2_COMPLETE\n")
print("[OK] Task 2: Session memory loaded!")
