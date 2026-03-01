"""
Centralized configuration for the entire application.
All tunable values live here — no magic numbers scattered in code.
"""
import os

# --- Paths ---
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(PROJECT_ROOT, "schema.json")
OUTPUT_BASE_DIR = os.path.join(PROJECT_ROOT, "output")

# --- Audio Processing (FFmpeg) ---
AUDIO_SAMPLE_RATE = 16000          # Hz — Whisper expects 16kHz
AUDIO_CHANNELS = 1                 # mono
AUDIO_SAMPLE_FORMAT = "s16"        # 16-bit signed
CHUNK_DURATION_SEC = 1800          # 30 minutes per chunk

# --- Transcription (Whisper) ---
WHISPER_MODEL_SIZE = "small"       # tiny | base | small | medium | large
WHISPER_COMPUTE_TYPE = "int8"      # int8 | float16 | float32
WHISPER_DEVICE = "cpu"             # cpu | cuda
WHISPER_BEAM_SIZE = 5

# --- PII Redaction (spaCy) ---
SPACY_MODEL = "en_core_web_sm"
AUDIT_LOG_PATH = "redaction_audit.enc"

# --- LLM (Gemini) ---
GEMINI_MODEL = "gemini-2.5-flash"  # gemini-2.5-pro | gemini-2.5-flash | gemini-2.0-flash
GEMINI_TEMPERATURE = 0.2           # Lower = more factual, higher = more creative
GEMINI_MAX_RETRIES = 5             # Quota guard retry attempts
GEMINI_INITIAL_BACKOFF = 2         # Seconds before first retry (doubles each attempt)

# --- Cleanup ---
CLEANUP_NORMALIZED_WAV = True      # Delete normalized.wav after pipeline completes
