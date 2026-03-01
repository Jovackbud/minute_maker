"""
AI Meeting Minutes Generator — CLI Entrypoint.
"""
import argparse
import sys
import os
import datetime
from config import OUTPUT_BASE_DIR, WHISPER_MODEL_SIZE, CLEANUP_NORMALIZED_WAV
from core.audio import normalize_audio, chunk_audio
from core.transcribe import transcribe_audio, segments_to_text
from core.redact import Redactor
from core.llm import Summarizer
from core.output import minutes_to_docx, save_json
from utils.logger import get_logger

logger = get_logger("mmg")


def _create_output_dir(date_str: str) -> str:
    """Create a timestamped output directory and return its path."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_name = f"output_{date_str}_{timestamp}"
    out_dir = os.path.join(OUTPUT_BASE_DIR, dir_name)
    os.makedirs(out_dir, exist_ok=True)
    logger.info(f"Output directory: {out_dir}")
    return out_dir


def _validate_date(date_str: str) -> str:
    """Validate date format YYYY-MM-DD."""
    try:
        datetime.datetime.strptime(date_str, "%Y-%m-%d")
        return date_str
    except ValueError:
        raise ValueError(f"Invalid date format: '{date_str}'. Expected YYYY-MM-DD.")


def _validate_time(time_str: str) -> str:
    """Validate time format HH:MM."""
    try:
        datetime.datetime.strptime(time_str, "%H:%M")
        return time_str
    except ValueError:
        raise ValueError(f"Invalid time format: '{time_str}'. Expected HH:MM (24-hour).")


def _validate_attendees(attendees_str: str) -> list[str]:
    """Parse and validate attendees string."""
    attendees = [a.strip() for a in attendees_str.split(",") if a.strip()]
    if not attendees:
        raise ValueError("Attendees list cannot be empty.")
    return attendees


def parse_args():
    parser = argparse.ArgumentParser(
        description="AI Meeting Minutes Generator (MMG) — Privacy-first, local-first."
    )
    parser.add_argument("--audio", required=False, help="Path to input audio file")
    parser.add_argument("--date", required=False, help="Date of the meeting (YYYY-MM-DD)")
    parser.add_argument("--start", required=False, help="Start time of the meeting (HH:MM)")
    parser.add_argument("--attendees", required=False, help="Comma-separated list of attendees")
    parser.add_argument("--model", required=False, default=WHISPER_MODEL_SIZE,
                        help=f"Whisper model size: tiny, base, small, medium, large (default: {WHISPER_MODEL_SIZE})")
    return parser.parse_args()


def run_pipeline(audio_path: str, metadata: dict, output_dir: str,
                 model_size: str = None, progress_callback=None):
    """
    Core pipeline — shared between CLI and GUI.
    All output files go to `output_dir`.
    progress_callback: optional callable(str) for GUI status updates.
    """
    def _progress(msg: str):
        logger.info(msg)
        if progress_callback:
            progress_callback(msg)

    normalized_path = os.path.join(output_dir, "normalized.wav")
    redacted_path = os.path.join(output_dir, "transcript_redacted.txt")
    json_path = os.path.join(output_dir, "minutes.json")
    docx_path = os.path.join(output_dir, "minutes.docx")

    try:
        # 1. Normalize Audio
        _progress("[Step 1/5] Normalizing audio with FFmpeg...")
        normalize_audio(audio_path, normalized_path)

        # 2. Chunk if needed
        _progress("[Step 2/5] Chunking audio (if needed)...")
        chunks = chunk_audio(normalized_path, output_dir=os.path.join(output_dir, "chunks"))

        # 3. Transcribe
        _progress("[Step 3/5] Transcribing audio locally (this may take a while)...")
        all_segments = []
        total_chunks = len(chunks)
        for i, chunk in enumerate(chunks):
            if total_chunks > 1:
                _progress(f"[Step 3/5] Transcribing chunk {i + 1}/{total_chunks}...")
            segments = transcribe_audio(
                chunk, model_size=model_size,
                chunk_index=i, total_chunks=total_chunks
            )
            all_segments.extend(segments)

        raw_transcript = segments_to_text(all_segments)
        logger.info(f"Raw transcript generated ({len(raw_transcript)} chars).")

        # 4. Redaction (MANDATORY LOCAL PRIVACY)
        _progress("[Step 4/5] Running local PII redaction (spaCy NER + Regex)...")
        redactor = Redactor()
        redacted_transcript = redactor.redact_text(raw_transcript)
        logger.info(f"Redaction complete. Length: {len(redacted_transcript)}")

        with open(redacted_path, "w", encoding="utf-8") as f:
            f.write(redacted_transcript)
        logger.info(f"Redacted transcript saved to '{redacted_path}'")

        # 5. LLM Summarization + Output
        _progress("[Step 5/5] Sending redacted text to Gemini LLM...")
        summarizer = Summarizer()
        minutes_dict = summarizer.generate_minutes(redacted_transcript, metadata)

        _progress("[Step 5/5] Generating Word document (.docx)...")
        save_json(minutes_dict, json_path)
        minutes_to_docx(minutes_dict, docx_path)

        logger.info("====================================")
        logger.info(f" SUCCESS: Minutes generated at '{docx_path}'")
        logger.info("====================================")

        return docx_path

    finally:
        # Clean up normalized WAV to save disk (configurable)
        if CLEANUP_NORMALIZED_WAV and os.path.exists(normalized_path):
            try:
                os.remove(normalized_path)
                logger.info(f"Cleaned up temporary file: {normalized_path}")
            except OSError as e:
                logger.warning(f"Could not remove {normalized_path}: {e}")


def main():
    if len(sys.argv) == 1:
        logger.info("No arguments provided. Launching GUI mode...")
        try:
            from gui import main as gui_main
            gui_main()
            return
        except ImportError as e:
            logger.error(f"Failed to launch GUI: {e}")
            logger.info("Use CLI: python mmg.py --audio <path> --date <date> --start <time> --attendees <list>")
            sys.exit(1)

    args = parse_args()

    if not args.audio or not args.date or not args.start or not args.attendees:
        logger.error("Missing required CLI arguments. Provide --audio, --date, --start, and --attendees.")
        sys.exit(1)

    # H1 fix: Validate input formats FIRST, before touching the filesystem
    try:
        validated_date = _validate_date(args.date)
        validated_time = _validate_time(args.start)
        validated_attendees = _validate_attendees(args.attendees)
    except ValueError as e:
        logger.error(f"Input validation failed: {e}")
        sys.exit(1)

    if not os.path.exists(args.audio):
        logger.error(f"Input file does not exist: {args.audio}")
        sys.exit(1)

    logger.info("====================================")
    logger.info("   AI Meeting Minutes Generator     ")
    logger.info("====================================")

    metadata = {
        "date": validated_date,
        "start": validated_time,
        "attendees": validated_attendees
    }

    # C7 fix: Create timestamped output directory
    output_dir = _create_output_dir(validated_date)

    try:
        run_pipeline(args.audio, metadata, output_dir, model_size=args.model)
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
