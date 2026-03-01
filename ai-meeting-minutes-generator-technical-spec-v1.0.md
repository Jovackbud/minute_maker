# Personal AI Meeting Minutes Generator — CTO Implementation Spec

**Format:** Markdown (developer handoff, copy-paste ready)
**Max meeting length:** 4 hours
**Privacy rule (non-negotiable):** **All audio must be anonymized locally. No raw/identifiable audio or unredacted transcripts leave the user’s device.**

---

## Executive summary (one line)

Build a mostly-PC tool that converts post-meeting audio → **mandatory local anonymization & transcription** → structured meeting minutes (downloadable **Word `.docx`**), using local processing to redact PII and the cloud LLM only for final high-quality summarization.

---

## Key architectural summary

```
User (PC) selects audio + metadata
        ↓
Audio normalization & enhancement (local)
        ↓
Local STT + diarization (local)
        ↓
Mandatory PII detection & redaction (local)
        ↓
(Optionally) synthesize anonymized audio for local playback (local)
        ↓
Send redacted transcript (text) to remote LLM (Gemini)
        ↓
Receive structured JSON minutes -> render to .docx, markdown, PDF
        ↓
Local encrypted storage / downloadable Word doc (user)
```

---

## Tools & major dependencies (one mention each)

* Google Gemini — primary LLM/backend for structured summarization.
* FFmpeg — audio conversion and chunking.
* Whisper — recommended local STT (quantized CPU models available).
* Vosk — lightweight STT fallback.
* pyannote.audio — speaker diarization (map speech → speaker IDs).
* spaCy — local NER for name detection and redaction.
* Coqui TTS — optional local TTS for anonymized audio synthesis.

> Use local models where possible. The cloud LLM (Google Gemini) will receive only redacted text.

---

## Core principles & constraints

1. **Privacy-first:** Raw audio and any plaintext containing identified PII are never sent out. Redaction happens locally and is auditable (encrypted logs).
2. **Cost & quota minimization:** Prefer sending redacted text (transcripts) rather than audio to the LLM — text consumes far fewer tokens/costs and avoids many upload quotas.
3. **Resilience:** Implement retries, exponential backoff, and local queueing for LLM requests if quotas are hit.
4. **User control:** Allow user to configure retention periods, explicit consent dialogs, and an “erase everything” option.

---

## Gemini quotas & design implications (must-read)

* **Quotas vary by account and model** — common quota dimensions: Requests Per Minute (RPM), Tokens Per Minute (TPM), Requests Per Day (RPD). Exact numbers depend on model and account. Treat quota values as *soft* and implement runtime checks.
* **Large audio uploads** may hit per-file limits on some endpoints. For 4-hour meetings (~460.8 MB as 16kHz/16-bit WAV), prefer local STT and redacted transcript upload rather than raw audio upload. If audio upload is required, use chunked upload via a Files API and ensure per-file limits (design for ≤2 GB per file if Files API is used).
* **Implementation requirement:** Build a `quota_guard` that (a) inspects API rate responses, (b) throttles outgoing calls, and (c) provides actionable messages to the user (wait, reduce transcript size, upgrade plan).
* **Two-stage summarization to save tokens:** For very long transcripts, first request an outline, then request detailed minutes for only the outline sections the user needs.

---

## Functional requirements (MVP)

* Accept common audio formats: MP3, WAV, M4A, FLAC, OGG.
* Normalize audio (WAV, 16kHz, 16-bit, mono).
* Perform local STT + speaker diarization → time-stamped segments.
* Mandatory PII detection and redaction (names → `SPEAKER_1`, emails/phones/IDs removed or replaced).
* Send **only redacted text** to LLM to generate structured minutes validated against a JSON schema.
* Produce a downloadable **Word `.docx`** file as the primary output (plus JSON, Markdown, optional PDF).
* Provide CLI and lightweight GUI (optional; MVP can be CLI only).
* Local encrypted storage for files and logs; configurable retention.

---

## Non-functional requirements (NFRs)

* **Security:** AES-256 encryption for stored artifacts. Secrets in OS keychain. No keys in repo.
* **Privacy:** Redaction audit log stored encrypted and accessible for user review only.
* **Performance:** Target reasonable processing time on common consumer hardware (8–16 GB RAM). Document benchmark times.
* **Reliability:** Automatic retry/backoff, persistent queue for pending LLM requests.
* **Testability:** Unit tests & integration tests for each module, sample audio dataset for CI.

---

## Architecture — detailed components

### 1. UI / CLI

* CLI first: `mmg generate --audio /path/to/file --date YYYY-MM-DD --start 09:00 --attendees "Alice,Bob"`
* Optional simple GUI: Electron (cross-platform) or Python/Tkinter; provide file picker and metadata form.
* Inputs validated locally; show file size estimate; show expected processing time.

### 2. Audio ingestion & normalization

* Use FFmpeg to convert any accepted format into WAV 16kHz mono signed 16-bit.
* Implement **audio enhancement**: noise reduction (simple spectral gating) and normalization.
* Chunking: default chunk = 30 minutes; configurable. Provide utility to rejoin transcript segments into a single transcript.

**Example FFmpeg conversion** (for devs — *do not* include entity wrappers in code blocks):

```bash
ffmpeg -i input.m4a -ac 1 -ar 16000 -sample_fmt s16 normalized.wav
```

### 3. Local STT + diarization

* Primary STT: Whisper (quantized CPU models) for accuracy and offline capability. Fallback: Vosk for very low resource machines.
* Speaker diarization: pyannote.audio to map speech → speaker labels (SPEAKER_1, SPEAKER_2). Diarization is optional for initial MVP but recommended to support action-item owner mapping.

**Outputs**

* Transcript file with tokens: `[{start, end, speaker_id, text}]` with timestamps.

### 4. Mandatory PII detection & redaction (local)

* Combine **regex rules** + **NER (spaCy)**:

  * Regex for emails, phone numbers, SSNs, IBANs, credit cards, common sensitive patterns.
  * spaCy NER to find PERSON and ORG tokens; map PERSON tokens to speaker placeholders or redact.
* Replace names with `SPEAKER_{n}` format where mapping exists; otherwise `"[REDACTED_NAME]"`.
* Remove or mask numeric identifiers (phone, SSN) with `"[REDACTED_PHONE]"` etc.
* Produce an encrypted redaction audit log: original snippet (hashed), redaction reason, timestamp.

**Redaction rules example (pseudocode)**:

```python
# pseudocode - rule-based + NER
text = concat(segments)
text = re.sub(email_regex, "[REDACTED_EMAIL]", text)
text = re.sub(phone_regex, "[REDACTED_PHONE]", text)
ents = nlp(text).ents
for e in ents:
    if e.label_ == "PERSON":
        text = text.replace(e.text, "[REDACTED_NAME]")
```

### 5. Optional anonymized audio synthesis (local)

* If product requires anonymized audio playback, synthesize from redacted transcript using a local TTS (Coqui TTS or similar). This audio is stored locally only and never uploaded.

### 6. LLM summarization (Google Gemini)

* **Only redacted text** is sent. Use the `GenerateContent` endpoint (or SDK equivalent) with a JSON Schema for structured output.
* **Prompting strategy:** include meeting metadata (date, start time, attendee placeholders) as a separate prompt block. Use explicit instructions to produce the required fields.

**Recommended JSON schema (developer to include as `response_json_schema`):**

```json
{
  "type": "object",
  "properties": {
    "date": {"type":"string"},
    "start_time": {"type":"string"},
    "end_time": {"type":"string"},
    "attendees": {"type":"array","items":{"type":"string"}},
    "agenda": {"type":"array","items":{"type":"string"}},
    "summary": {"type":"string"},
    "decisions": {"type":"array","items":{"type":"string"}},
    "action_items": {
       "type":"array",
       "items":{
          "type":"object",
          "properties":{
            "task":{"type":"string"},
            "owner":{"type":"string"},
            "due_date":{"type":"string"}
          }
       }
    }
  },
  "required":["date","start_time","attendees","summary"]
}
```

**LLM call considerations**

* Use chunked or multi-stage prompting for very large transcripts (outline → expand) to save tokens.
* Implement `quota_guard` to parse rate limit headers and error codes; on throttle, requeue and inform user.
* Log token usage and provide summary to the user after run.

### 7. Output generation (primary: Word `.docx`)

* Canonical internal representation: validated JSON minutes.
* Renderers:

  * **Word `.docx`**: use `python-docx` to build a templated document (title, meeting metadata, attendees, agenda, summary, decisions, action items table). Make the `.docx` available as a local download/save.
  * Markdown & PDF (optional): `markdown` → `pdfkit` or `pandoc` if needed.

**Example `.docx` generation (high-level pseudocode):**

```python
from docx import Document
doc = Document()
doc.add_heading(f'Meeting Minutes — {date}', level=1)
doc.add_paragraph(f'Start: {start_time}   End: {end_time}')
doc.add_heading('Attendees', level=2)
for a in attendees:
    doc.add_paragraph(a, style='List Bullet')
# add agenda, summary, decisions, action items (table)
doc.save('minutes.docx')
```

---

## Data model & JSON schema (canonical)

* Use the JSON schema provided earlier as canonical.
* Also store intermediate artifacts:

  * `normalized.wav` (local, optional retention)
  * `transcript_raw.jsonl` (time-stamped segments)
  * `transcript_redacted.txt`
  * `redaction_audit.enc` (encrypted)
  * `minutes.json` (final validated schema)
  * `minutes.docx` (downloadable)

Retention defaults:

* Raw normalized audio: delete after 7 days (configurable).
* Raw transcript: **never store unredacted**; if used, keep encrypted and local only (default: delete immediately after redaction).
* Redacted transcript & minutes: keep for 30 days (configurable by user).

---

## Security & privacy implementation details

* **Encryption:** Use OS keychain for the LLM API key; AES-256 for files at rest.
* **Least privilege:** The app runs with user permissions only; avoid any background daemons that send telemetry.
* **Audit trail:** Redaction audit log includes hashed original tokens (not plaintext), redaction reason, timestamp, and user ID. Store audit logs encrypted.
* **User consent:** On first run, show clear wording that anonymization is mandatory and that only redacted text is sent to the cloud. Require explicit confirmation before first cloud call.

---

## Error handling & quota management

* Implement `quota_guard` to:

  1. Inspect API responses for rate/limit headers or specific error codes.
  2. Exponential backoff + requeue on transient errors.
  3. If daily quota exhausted, return a user-friendly message and persist queue for next day or allow user to opt into paid plan.
* If `GenerateContent` returns malformed JSON, attempt one auto-repair pass with a constrained follow-up prompt; if unresolved, fail gracefully and provide raw redacted transcript for manual review.

---

## Testing & QA plan

**Unit tests**

* Normalization, chunking, STT integration, diarization, redaction regex/NER, docx generation modules.

**Integration tests**

* Short meeting (10 min) single speaker → end-to-end.
* Medium meeting (60 min) multi-speaker → diarization + action item owners.
* Long meeting (4 hours) processed via chunking → consolidation → minutes.

**Security tests**

* Inject various PII forms (phone, email, national ID, postal address) into test transcripts; assert redaction success.
* Verify that no unredacted PII is sent to the cloud (simulate network capture).

**Performance tests**

* Benchmarks on target hardware (8 GB RAM laptop and 16 GB machine) for: normalization, STT, redaction, LLM summarization.

---

## Milestones, tickets & timeline (example sprints)

**Sprint 0 (1 week)** — Repo, CI, FFmpeg normalization, chunking

* TICKET-001 Repo scaffold & env
* TICKET-002 FFmpeg integration & chunking

**Sprint 1 (2 weeks)** — Local STT + diarization + redaction

* TICKET-010 Whisper integration (transcribe chunks)
* TICKET-011 pyannote integration (diarization)
* TICKET-012 spaCy NER + regex redactor
* TICKET-013 Redaction audit & encryption

**Sprint 2 (2 weeks)** — LLM integration & schema + output generation

* TICKET-020 Gemini client wrapper + quota_guard
* TICKET-021 Prompt & schema builder + tests
* TICKET-022 `.docx` renderer (python-docx) + unit tests

**Sprint 3 (1 week)** — QA, security review, packaging

* TICKET-030 Integration tests & benchmarks
* TICKET-031 Security & privacy audit

**Sprint 4 (optional)** — GUI, installer, advanced anonymized audio TTS

* TICKET-040 Electron GUI (optional)
* TICKET-041 Anonymized TTS via Coqui (local)

---

## Developer handoff package (what CTO will provide)

* Repo skeleton & CI config.
* Sample audio dataset (short, 1hr, 4hr) — synthetic/anonymized.
* Gemini prompts & JSON schema file.
* Example environment variables template and local dev onboarding instructions.
* Access to a dev Gemini API key (per-developer env; keys stored in OS keychain; rotate regularly).

---

## Acceptance criteria (for product owner)

1. **Functional:** From a 4-hour meeting audio file: produces validated `minutes.json` and downloadable `minutes.docx`.
2. **Privacy:** Confirm no raw audio or unredacted transcript is sent to cloud in 10 randomized test runs.
3. **Quality:** Gemini returns schema-compliant JSON in ≥9/10 curated meetings; action items correct in ≥80% of cases for medium-length meetings.
4. **Stability:** System handles quota throttling gracefully and requeues operations without data loss.

---

## Example developer snippets & guidance

**Python docx generation (concept):**

```python
from docx import Document

def minutes_to_docx(minutes: dict, out_path: str):
    doc = Document()
    header = f"Meeting Minutes — {minutes.get('date')}"
    doc.add_heading(header, level=1)
    doc.add_paragraph(f"Start: {minutes.get('start_time')}   End: {minutes.get('end_time')}")
    doc.add_heading("Attendees", level=2)
    for a in minutes.get('attendees', []):
        doc.add_paragraph(a, style='List Bullet')
    doc.add_heading("Agenda", level=2)
    for item in minutes.get('agenda', []):
        doc.add_paragraph(f"- {item}")
    doc.add_heading("Summary", level=2)
    doc.add_paragraph(minutes.get('summary', ''))
    doc.add_heading("Decisions", level=2)
    for d in minutes.get('decisions', []):
        doc.add_paragraph(f"- {d}")
    doc.add_heading("Action Items", level=2)
    # create table for action items
    items = minutes.get('action_items', [])
    if items:
        table = doc.add_table(rows=1, cols=3)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Task'
        hdr_cells[1].text = 'Owner'
        hdr_cells[2].text = 'Due Date'
        for it in items:
            row_cells = table.add_row().cells
            row_cells[0].text = it.get('task', '')
            row_cells[1].text = it.get('owner', '')
            row_cells[2].text = it.get('due_date', '')
    doc.save(out_path)
```

**Chunk consolidation (concept)**

* Keep segment timestamps relative to full meeting when chunking.
* After summarization, reconcile chunk-level summaries into final document using LLM (outline → merge).

---

## Risk register (top items)

* **Quota exhaustion** — mitigate with local STT + two-stage summarization, `quota_guard`.
* **STT accuracy on noisy conference audio** — mitigate with noise reduction preprocessing and user guidance for mic placement.
* **PII detection misses** — mitigate by combining regex + NER + manual review flag (show redaction count and let user review before sending to cloud).
* **Large meeting size** — chunking, two-stage summarization, and local processing reduce risk.

---

## Final notes (CTO direction)

* This project must prioritize privacy and user control: **do not** add any feature that uploads raw audio or unredacted text without explicit, auditable consent and admin toggle.
* Begin with a CLI MVP (fastest path). After passing security and QA, add a minimal GUI and packaging for Windows/macOS/Linux.
* Instrument token & quota usage metrics locally so the user can see how close they are to limits and make informed choices.
* I will prepare the GitHub issue backlog and developer onboarding README next (includes exact install steps, sample commands, and the JSON schema file). Let me know if you want that generated now.

---

### Appendices

* **Appendix A — Audio size reference**
  WAV 16 kHz, 16-bit, mono: ≈ **1.92 MB/min** → **~460.8 MB** for 240 minutes (4 hours). Use this to plan chunk sizes and disk requirements.

* **Appendix B — Example prompts (for devs to refine)**

  * System prompt: “You are an assistant that produces meeting minutes in strict JSON following this schema. Use the provided redacted transcript and fill `summary`, `decisions`, `action_items` etc. Be concise and factual.”
  * Follow-up: “If text exceeds token length, produce an outline and highlight sections for expansion.”

---
