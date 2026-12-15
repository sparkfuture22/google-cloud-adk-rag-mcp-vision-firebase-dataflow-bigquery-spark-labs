#!/usr/bin/env python3
"""
Task 1: Create Your First Agent
Learn how to define an ADK agent with name, model, and instruction.

ADK agents need three core components:
- name: The agent's identity (like a microservice name)
- model: The LLM to use (gemini-2.5-flash)
- instruction: The system prompt defining behavior

Run with: adk run travel_assistant
"""

import os
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

# Connect to LiteLLM proxy
model = LiteLlm(
    model="openai/gemini-2.5-flash",
    api_key="sk-adk-lab-123",
    api_base="http://localhost:4000"
)

# TODO: Complete the agent creation with name and instruction
root_agent = LlmAgent(
    name="___",                  # TODO 1: Use "travel_assistant"
    model=model,
    instruction="___"            # TODO 2: Write instruction like "You are a helpful travel assistant for TravelWise. Help customers plan trips and answer travel questions."
)

# Create marker file when this module is loaded
os.makedirs("/root/markers", exist_ok=True)
with open("/root/markers/task1_complete.txt", "w") as f:
    f.write("TASK1_COMPLETE\n")
