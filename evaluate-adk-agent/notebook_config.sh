#!/bin/bash -e
echo "STARTUP-SCRIPT: START"

# Replace placeholders using the local variables
sed -i "s|__GEMINI_FLASH_MODEL_ID__|gemini-3.8-flash|g" /home/jupyter/evaluating_adk_agents.ipynb || true

echo "STARTUP-SCRIPT: END"
