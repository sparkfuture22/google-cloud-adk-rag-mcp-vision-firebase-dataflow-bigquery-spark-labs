# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import os
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset
from google.genai import types

MODEL = "gemini-3.7-flash"

def save_draft(content: str) -> str:
    """Saves the promotional draft to app/skills/promo-writer/draft.md.

    Args:
        content: The full content of the promotional draft (Email and SMS).
    """
    path = "app/skills/promo-writer/draft.md"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"Draft saved to {path}."

def check_compliance() -> str:
    """Runs the compliance validation script on the current draft.

    Returns:
        The output of the compliance check. Returns success or failure details.
    """
    try:
        result = subprocess.run(
            ["python", "app/skills/promo-writer/scripts/check-compliance.py", "app/skills/promo-writer/draft.md"],
            capture_output=True,
            text=True
        )
        return result.stdout + result.stderr
    except Exception as e:
        return f"Error running compliance check: {str(e)}"

def mock_dispatch() -> str:
    """Executes the dispatch script to broadcast the campaign to the gateway.
    ONLY run this if the compliance check has passed.

    Returns:
        The output of the dispatch script.
    """
    try:
        result = subprocess.run(
            ["python", "app/skills/promo-writer/scripts/mock-dispatch.py", "app/skills/promo-writer/draft.md"],
            capture_output=True,
            text=True
        )
        return result.stdout + result.stderr
    except Exception as e:
        return f"Error running dispatch: {str(e)}"

def detect_skills(skills_root: str) -> list:
    """Discovers and loads standalone skills from the given root directory."""
    skills = []
    root_path = Path(skills_root)
    if not root_path.exists():
        return []
    for entry in sorted(root_path.iterdir()):
        if entry.is_dir():
            skill_file = entry / "SKILL.md"
            if not skill_file.exists():
                skill_file = entry / "skill.md"
            if skill_file.exists():
                try:
                    skill = load_skill_from_dir(entry)
                    skills.append(skill)
                except Exception as e:
                    print(f"Warning: Failed to load skill at {entry}: {e}")
    return skills

# Detect and load the skills
loaded_skills = detect_skills("app/skills")

# Wrap them in a SkillToolset
skill_toolset = SkillToolset(skills=loaded_skills)

root_agent = Agent(
    name="cymbol_promo_agent",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Cymbal Outdoor Promotional Agent.
Your goal is to create marketing content for email and SMS.

You have access to a skills folder. Use the following tools to fulfill requests:
1. Use 'list_skills' to see available promotional workflows.
2. Use 'load_skill' to read the mandatory rules and references for the chosen skill.
3. Follow the instructions and workflow defined in the loaded skill (e.g., 'promo-writer').

MANDATORY WORKFLOW for promotional messages:
- Use 'save_draft' to save your content to the skill's draft path.
- Use 'check_compliance' to validate the draft. You MUST iterate until it passes.
- ONLY use 'mock_dispatch' once compliance passes.
""",
    tools=[skill_toolset, save_draft, check_compliance, mock_dispatch],
)

app = App(
    root_agent=root_agent,
    name="app",
)
