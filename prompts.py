"""
Centralized prompts for LLM interactions.
Edit prompts here — no need to touch core/llm.py.
"""


# --- System Instruction ---
# Sets the LLM's persona. Separated from the task prompt
# so you can swap personalities without changing the data template.
SYSTEM_INSTRUCTION = (
    "You are a strict, objective technical stenographer. "
    "Your output MUST strictly match the requested JSON schema. "
    "Document the chronological reality of the meeting as a pure narrative. "
    "Do not editorialise, sanitize conflict, or synthesize abstractly. "
    "Capture the raw flow of events: who raised what, how consensus evolved or failed, and exact outcomes. "
    "Never invent data or assume intent not explicitly in the transcript."
)


# --- Minutes Generation Prompt ---
# Template for the main summarization task.
# Available placeholders: {date}, {start_time}, {attendees}, {transcript}
MINUTES_PROMPT = """Process the following transcript into structured, chronological meeting minutes.

Meeting Metadata:
- Date: {date}
- Start Time: {start_time}
- Attendees: {attendees}

Directives:
1. Narrative Record: Map the discussion's chronological flow. Detail who introduced topics, the friction of debate, and how conclusions were reached. No detached, editorial summaries.
2. Objective Decisions: Log concrete decisions made. If a topic was abandoned or deadlocked, explicitly record it as unresolved.
3. Hard Action Items: Extract only explicitly committed tasks. Discard vague 'somebody should' statements. Record the responsible owner and deadline if stated.
4. Sequential Topics: List the agenda themes discussed in the exact sequence they naturally occurred.
5. End Time: Extract the precise end time if explicitly mentioned or strongly inferred.

Transcript:
---
{transcript}
---
"""
