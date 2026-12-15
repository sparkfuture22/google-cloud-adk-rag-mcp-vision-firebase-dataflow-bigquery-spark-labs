#!/usr/bin/env python3
"""
Environment Verification Script for Lab 1

This script checks that all required components are installed and configured.
Run this script to verify your environment is ready for the lab.
"""

import os
import sys

def check_python_version():
    """Check Python version is 3.9+"""
    version = sys.version_info
    if version.major >= 3 and version.minor >= 9:
        print(f"[OK] Python version: {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"[ERROR] Python 3.9+ required, found: {version.major}.{version.minor}")
        return False


def check_virtual_env():
    """Check if running in virtual environment"""
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print(f"[OK] Virtual environment active: {sys.prefix}")
        return True
    else:
        print("[WARNING] Not running in virtual environment")
        print("         Run: source /root/venv/bin/activate")
        return False


def check_adk_installed():
    """Check if Google ADK is installed"""
    try:
        import google.adk
        print("[OK] Google ADK installed")
        return True
    except ImportError:
        print("[ERROR] Google ADK not installed")
        print("        Run: pip install google-adk")
        return False


def check_litellm_installed():
    """Check if LiteLLM is installed"""
    try:
        import litellm
        print("[OK] LiteLLM installed")
        return True
    except ImportError:
        print("[ERROR] LiteLLM not installed")
        print("        Run: pip install litellm")
        return False


def check_litellm_proxy():
    """Check if LiteLLM proxy is running"""
    import urllib.request
    import urllib.error
    
    try:
        req = urllib.request.Request(
            "http://localhost:4000/health",
            headers={"Authorization": "Bearer sk-adk-lab-123"}
        )
        response = urllib.request.urlopen(req, timeout=5)
        print("[OK] LiteLLM proxy running on http://localhost:4000")
        return True
    except urllib.error.URLError:
        print("[ERROR] LiteLLM proxy not running")
        print("        Check startup script or run manually")
        return False
    except Exception as e:
        print(f"[WARNING] Could not check LiteLLM proxy: {e}")
        return False


def create_marker():
    """Create marker file to indicate successful verification"""
    os.makedirs("/root/markers", exist_ok=True)
    with open("/root/markers/environment_verified.txt", "w") as f:
        f.write("ENVIRONMENT_VERIFIED\n")
    print("[OK] Environment verification marker created")


def main():
    print("=" * 60)
    print("Lab 1: Environment Verification")
    print("=" * 60)
    print()
    
    results = []
    results.append(check_python_version())
    results.append(check_virtual_env())
    results.append(check_adk_installed())
    results.append(check_litellm_installed())
    results.append(check_litellm_proxy())
    
    print()
    print("=" * 60)
    
    if all(results):
        print("All checks passed! Environment is ready.")
        create_marker()
        print("=" * 60)
        print()
        print("Next Steps:")
        print("  1. Open task_1_first_agent/travel_assistant/agent.py")
        print("  2. Complete the TODOs")
        print("  3. Run: adk web --host 0.0.0.0 --port 8000")
        return 0
    else:
        print("Some checks failed. Please fix the issues above.")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
