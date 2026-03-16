# Sovereign Minute Maker

**Privacy-First, Local-First AI Meeting Minutes Generator.**

This application transforms raw meeting audio into strictly structured, chronological meeting minutes in `.docx` format. It operates on a principle of maximum local sovereignty—transcription and PII redaction happen 100% locally on your machine before any data is sent to an external LLM for final generation.

## 🦅 Core Principles

*   **Sovereignty & Privacy by Default:** Audio never leaves your machine. Transcription is handled locally using Whisper. Text is rigorously stripped of Personally Identifiable Information (PII) using a local spaCy NLP model before ever reaching an API.
*   **First-Principles Engineering:** No bloated frameworks. Pure Python core relying only on verified, specialized dependencies.
*   **Chronological Reality:** Doesn't write sanitized "corporate editorial" summaries. It maps the raw flow of events, capturing conflict, resolution, and objective action items.
*   **Minimal Surface Area:** Handles only what is necessary: clean the audio, transcribe, redact, format, and generate. Temporary local files are aggressively cleaned up.

---

## 🛠️ Installation (For GitHub Users)

If you are pulling this project from GitHub, follow these precise steps to establish your pristine local environment.

### 1. Prerequisites

*   **Python 3.10+**: Ensure Python is installed and accessible in your system's PATH.
*   **FFmpeg**: Used for essential audio normalization and chunking. Must be installed and available in your system's PATH.
    *   *Windows*: Download the essentials build from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) or install via `winget install ffmpeg`.
    *   *macOS*: `brew install ffmpeg`
    *   *Linux*: `sudo apt install ffmpeg`

### 2. Clone and Setup Environment

```bash
# Clone the repository
git clone https://github.com/yourusername/minute_maker.git
cd minute_maker

# Create a clean virtual environment to contain dependencies
python -m venv venv

# Activate the virtual environment
# On Windows:
.\venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install the strict dependency requirements
pip install -r requirements.txt

# Download the required local PII redaction model (spaCy)
python -m spacy download en_core_web_sm
```

### 3. API Key Configuration

Only the final text formatting step uses Google's Gemini API. 

1. Duplicate the `.env.example` file and rename it to `.env`.
2. Insert your Gemini API key:
   ```env
   GEMINI_API_KEY="your_actual_api_key_here"
   ```

---

## 🚀 How to Use

You can run the application via a Graphical User Interface (GUI) for ease of use, or via the Command Line Interface (CLI) for automation and speed.

### Method A: The GUI (Recommended for Visual Workflows)

The GUI provides a direct, minimal interface to process your audio.

1. Ensure your virtual environment is activated.
2. Run the application without arguments:
   ```bash
   python mmg.py
   ```
3. A graphical window will appear. 
4. Select your audio file (e.g., `download.wav`), enter the meeting date, start time, and a comma-separated list of attendees.
5. Click **Generate Minutes**. You will see the pipeline progress locally.

### Method B: The Terminal / CLI (Recommended for Speed & Automation)

For programmatic access or rapid execution without UI overhead, use the command-line interface.

1. Ensure your virtual environment is activated.
2. Provide the minimum required parameters `--audio`, `--date`, `--start`, and `--attendees`.

**Basic Terminal Usage:**
```bash
python mmg.py --audio "path/to/meeting.wav" --date "YYYY-MM-DD" --start "HH:MM" --attendees "Alice, Bob, Charlie"
```

**Testing Example:**
```bash
python mmg.py --audio download.wav --date 2026-03-15 --start 16:00 --attendees "Alice, Bob"
```

*Optional Configuration:* 
You can alter the local Whisper transcription model size via the CLI (options: `tiny`, `base`, `small`, `medium`, `large`). A larger model increases accuracy but requires more local memory and time.
```bash
python mmg.py --audio meeting.wav --date 2026-03-15 --start 16:00 --attendees "Alice, Bob" --model medium
```

---

## 📂 Output and Artifacts

Upon completion, the application creates a timestamped folder inside the local `output/` directory containing:

1. `minutes.docx` - The final, structured chronological narrative of your meeting ready for reading.
2. `minutes.json` - A raw strict JSON representation of the meeting elements in case you wish to pipe it into another system programmatically.
3. `transcript_redacted.txt` - The sanitized plaintext transcript, proving exactly what text left your machine.

Temporary bloat like normalized `.wav` audio files is automatically deleted to preserve local disk space.
