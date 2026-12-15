#!/usr/bin/env python3
"""
Task 4: Complete Demo
Experience the full agent with session memory and state working together.
"""

import os
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner

import os
from dotenv import load_dotenv
load_dotenv()

# Connect to LiteLLM proxy
# model = LiteLlm(
#     model="openai/gemini-2.5-flash",
#     api_key="sk-adk-lab-123",
#     api_base="http://localhost:4000"
# )

model = LiteLlm(
    model="openai/gpt-4o-mini"

)

# model = LiteLlm(
#     model="google_genai:gemini-3.1-flash-lite"

# )

# Complete agent with session memory and state awareness (all pre-filled)
root_agent = LlmAgent(
    name="travel_assistant",
    model=model,
    instruction="""You are a helpful travel assistant for TravelWise. 

Your capabilities:
- Help customers plan trips to any destination
- Answer travel questions about destinations, attractions, food, culture
- Remember user preferences throughout the conversation
- Store structured information like budget and travel dates
- Provide personalized recommendations based on context

Be friendly, helpful, and remember what the user tells you during the conversation."""
)

# Session memory configured
session_service = InMemorySessionService()

runner = Runner(
    agent=root_agent,
    app_name="travel_assistant",
    session_service=session_service
)

# Create marker file when agent is loaded
# os.makedirs("/root/markers", exist_ok=True)
# with open("/root/markers/task4_complete.txt", "w") as f:
#     f.write("TASK4_COMPLETE\n")
# print("[OK] Task 4: Complete demo loaded!")
# print("[INFO] Session memory and state are active.")
