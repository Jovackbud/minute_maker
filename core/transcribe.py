"""
Local STT via faster-whisper.
"""
import time
from faster_whisper import WhisperModel
from config import WHISPER_MODEL_SIZE, WHISPER_COMPUTE_TYPE, WHISPER_DEVICE, WHISPER_BEAM_SIZE
from utils.logger import get_logger

logger = get_logger("core.transcribe")

# Module-level model cache — avoids reloading per chunk
_model_cache: dict[str, WhisperModel] = {}


def _get_model(model_size: str = None, compute_type: str = None) -> WhisperModel:
    """Get or create a cached WhisperModel instance."""
    model_size = model_size or WHISPER_MODEL_SIZE
    compute_type = compute_type or WHISPER_COMPUTE_TYPE

    cache_key = f"{model_size}_{compute_type}"
    if cache_key not in _model_cache:
        logger.info(f"Loading faster-whisper model '{model_size}' with {compute_type} compute type...")
        start_load = time.time()
        _model_cache[cache_key] = WhisperModel(model_size, device=WHISPER_DEVICE, compute_type=compute_type)
        logger.info(f"Model loaded in {time.time() - start_load:.2f}s")
    else:
        logger.info(f"Reusing cached model '{model_size}' ({compute_type}).")
    return _model_cache[cache_key]


def transcribe_audio(audio_path: str, model_size: str = None, compute_type: str = None,
                     chunk_index: int = 0, total_chunks: int = 1) -> list[dict]:
    """
    Transcribes audio using faster-whisper.
    Returns a list of dicts with start, end, and text keys.
    """
    model = _get_model(model_size, compute_type)

    progress_prefix = f"[Chunk {chunk_index + 1}/{total_chunks}] " if total_chunks > 1 else ""
    logger.info(f"{progress_prefix}Starting transcription for {audio_path}...")
    start_transcribe = time.time()

    segments, info = model.transcribe(audio_path, beam_size=WHISPER_BEAM_SIZE)

    logger.info(f"{progress_prefix}Detected language '{info.language}' with probability {info.language_probability:.4f}")

    result_segments = []
    for segment in segments:
        result_segments.append({
            "start": segment.start,
            "end": segment.end,
            "text": segment.text.strip()
        })

    elapsed = time.time() - start_transcribe
    logger.info(f"{progress_prefix}Transcription finished in {elapsed:.2f}s. Extracted {len(result_segments)} segments.")
    return result_segments


def segments_to_text(segments: list[dict]) -> str:
    """Flattens a list of segments into a single readable transcript."""
    lines = [s["text"] for s in segments]
    return " ".join(lines)
