   # Copyright 2026 Google LLC
   #
   # Licensed under the Apache License, Version 2.0 (the "License");
   # you may not use this file except in compliance with the License.
   # You may obtain a copy of the License at
   #
   #     http://www.apache.org/licenses/LICENSE-2.0
   #
   # Unless required by applicable law or agreed to in writing, software
   # distributed under the License is distributed on an "AS IS" BASIS,
   # WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   # See the License for the specific language governing permissions and
   # limitations under the License.

"""Translation tool using Gemini."""

from google.adk.agents import Agent
from google.adk.tools.agent_tool import AgentTool
from pydantic import BaseModel, Field

class Translation(BaseModel):
      """Translation of common phrases."""
      destination: str = Field(description="The city or country name")
      language: str = Field(description="The local language")
      phrases: dict[str, str] = Field(description="Dictionary of English phrase to Local phrase")

translation_agent = Agent(
model="gemini-3.5-flash",
name="get_common_phrases",
description="Returns common phrases in the local language for a given destination.",
instruction="""
You are a helpful travel translator.
Given a destination (city or country), identify the primary local language.
Then provide a dictionary of 5-10 essential travel phrases.
Include: Hello, Thank you, Please, Excuse me, Help, and any others that are culturally important.

      Return the result strictly as a valid JSON object matching the Translation schema.
      """,
      output_schema=Translation,

)

# Expose as an AgentTool

get_common_phrases = AgentTool(agent=translation_agent)