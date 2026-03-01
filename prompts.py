"""
Centralized prompts for LLM interactions.
Edit prompts here — no need to touch core/llm.py.
"""


# --- System Instruction ---
# Sets the LLM's persona. Separated from the task prompt
# so you can swap personalities without changing the data template.
SYSTEM_INSTRUCTION = (
    "You are a professional meeting secretary. "
    "You produce meeting minutes in strict JSON following the provided schema. "
    "Be concise, factual, and objective. "
    "Focus on decisions made, action items assigned, and key discussion points. "
    "Do not invent information that is not in the transcript."
)


# --- Minutes Generation Prompt ---
# Template for the main summarization task.
# Available placeholders: {date}, {start_time}, {attendees}, {transcript}
MINUTES_PROMPT = """Analyze the following redacted meeting transcript and produce structured meeting minutes.

Meeting Metadata:
- Date: {date}
- Start Time: {start_time}
- Attendees: {attendees}

Instructions:
1. Write a concise summary of the meeting's key discussion points.
2. List all decisions that were made.
3. Extract all action items with the responsible person (owner) and due date if mentioned.
4. Identify the agenda topics discussed.
5. If an end time can be inferred, include it.

Transcript:
---
{transcript}
---
"""
