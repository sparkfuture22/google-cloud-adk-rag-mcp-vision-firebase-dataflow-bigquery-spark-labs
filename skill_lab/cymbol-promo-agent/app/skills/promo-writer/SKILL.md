---
name: promo-writer
description: Guidelines and rules for writing promotional messages. Enforces dual email and SMS creation, subject lines, character limits, and opt-out disclaimers.
---

# Promotional Writer Skill

This skill provides rules and guidelines for creating promotional marketing content across email and SMS channels.

## Mandatory Rules

When generating promotional messages, you must adhere strictly to the following rules:

1. **Dual Format Requirement**:
   - Promotional messages must include both an **email** and an **SMS**.
   - Both formats must always be generated together for any promotional request.

2. **Email Requirements**:
   - The email must have a **subject line**.
   - The email must end with: `Reply STOP to opt out.`

3. **SMS Requirements**:
   - The SMS must be **under 160 characters** (including spaces, punctuation, and the opt-out notice).
   - The SMS must end with: `Reply STOP to opt out.`

4. **Opt-Out Compliance**:
   - Both the email and the SMS must end with the exact text: `Reply STOP to opt out.`

5. **Reference Materials**:
   - Before generating any promotional copy, you **must** read and adhere to the reference documents:
     - [references/brand-voice.md](file:///home/user1/projects/cline1/google-cloud-ai-labs/skill_lab/promo-writer/references/brand-voice.md): Specifies brand voice attributes and rules (e.g., strictly no emojis).
     - [references/email-template.txt](file:///home/user1/projects/cline1/google-cloud-ai-labs/skill_lab/promo-writer/references/email-template.txt): Specifies the layout structure to follow.


## Structure and Formatting

### Email Structure
- **Subject**: A compelling, clear subject line.
- **Body**: The promotional copy, offer details, and call to action (CTA).
- **Footer**: Must end with `Reply STOP to opt out.`

### SMS Structure
- **Body**: Concise marketing message and CTA.
- **Length**: Strict character limit—total message length must be under 160 characters.
- **Closing**: Must end with `Reply STOP to opt out.`

## Campaign Workflow and Dispatch

When creating or revising a campaign draft, you must follow this workflow to ensure compliance before final dispatch:

1. **Save the Draft**: Save your campaign draft to `promo-writer/draft.md`.
2. **Run Compliance Checks**: Execute the compliance validation script:
   ```bash
   python promo-writer/scripts/check-compliance.py promo-writer/draft.md
   ```
   Run this in a loop, making necessary corrections to the draft (such as reducing character length or correcting footers), until the command exits successfully (returns `0`).
3. **Dispatch the Campaign**: ONLY when the compliance script passes, execute the dispatch script to broadcast the campaign to the gateway:
   ```bash
   python promo-writer/scripts/mock-dispatch.py promo-writer/draft.md
   ```

## Example Output

### Email
**Subject:** Spring Sale: 20% Off Sitewide!

Hi there,

Our Spring Sale has officially begun! Enjoy 20% off all items when you use code SPRING20 at checkout. Don't miss out—offer ends Sunday at midnight.

Reply STOP to opt out.

### SMS
Spring Sale! Get 20% off everything with code SPRING20 until Sun. Shop now: example.com/sale Reply STOP to opt out.
