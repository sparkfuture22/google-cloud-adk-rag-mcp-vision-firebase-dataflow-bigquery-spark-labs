import sys
import os
import re

def main():
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    else:
        filepath = "promo-writer/draft.md"
        if not os.path.exists(filepath):
            filepath = "draft.md"

    if not os.path.exists(filepath):
        print(f"Error: Draft file '{filepath}' not found.")
        sys.exit(1)

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Find Email section and SMS section
    sms_match = re.search(r'(?:###|##)?\s*SMS\s*\n+(.*?)(?:\n+###|\n+##|$)', content, re.DOTALL | re.IGNORECASE)
    if not sms_match:
        # Fallback search
        sms_match = re.search(r'SMS:\s*\n*(.*?)(?:\n+[A-Z]|$)', content, re.DOTALL | re.IGNORECASE)

    if not sms_match:
        print("Error: Could not locate SMS section in draft. Make sure it has a '### SMS' header.")
        sys.exit(1)

    sms_text = sms_match.group(1).strip()
    print(f"Detected SMS content:\n---\n{sms_text}\n---")

    compliance_passed = True

    # 1. Validate SMS length (<160 characters)
    sms_len = len(sms_text)
    if sms_len >= 160:
        print(f"FAIL: SMS is {sms_len} characters long. It must be strictly less than 160 characters.")
        compliance_passed = False
    else:
        print(f"PASS: SMS length is {sms_len} characters (< 160).")

    # 2. Validate opt-out footer "Reply STOP to opt out."
    footer = "Reply STOP to opt out."
    if not sms_text.endswith(footer):
        print(f"FAIL: SMS does not end with the exact opt-out footer: '{footer}'")
        compliance_passed = False
    else:
        print("PASS: SMS contains the correct opt-out footer.")

    # Also check Email opt-out footer for completeness
    email_match = re.search(r'(?:###|##)?\s*Email\s*\n+(.*?)(?:\n+###|\n+##|$)', content, re.DOTALL | re.IGNORECASE)
    if email_match:
        email_text = email_match.group(1).strip()
        if not email_text.endswith(footer):
            print(f"FAIL: Email does not end with the exact opt-out footer: '{footer}'")
            compliance_passed = False
        else:
            print("PASS: Email contains the correct opt-out footer.")
    else:
        print("WARNING: Could not locate Email section to validate its footer.")

    if compliance_passed:
        print("\nCOMPLIANCE CHECK: PASSED")
        sys.exit(0)
    else:
        print("\nCOMPLIANCE CHECK: FAILED")
        sys.exit(1)

if __name__ == "__main__":
    main()
