"""
Audio normalization and chunking via FFmpeg.
"""
import subprocess
import shutil
import os
from config import (
    AUDIO_SAMPLE_RATE, AUDIO_CHANNELS, AUDIO_SAMPLE_FORMAT,
    CHUNK_DURATION_SEC,
)
from utils.logger import get_logger

logger = get_logger("core.audio")


def _check_ffmpeg():
    """Verify ffmpeg and ffprobe are available on PATH."""
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise EnvironmentError(
                f"'{tool}' not found on PATH. "
                f"Please install FFmpeg: https://ffmpeg.org/download.html"
            )


def normalize_audio(input_path: str, output_path: str) -> str:
    """
    Converts audio to 16kHz, 16-bit, mono WAV using FFmpeg.
    """
    _check_ffmpeg()
    logger.info(f"Normalizing {input_path} to {output_path}")
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-ac", str(AUDIO_CHANNELS),
        "-ar", str(AUDIO_SAMPLE_RATE),
        "-sample_fmt", AUDIO_SAMPLE_FORMAT,
        output_path
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        logger.info("Normalization complete.")
        return output_path
    except FileNotFoundError:
        raise EnvironmentError("ffmpeg binary not found. Please install FFmpeg.")
    except subprocess.CalledProcessError as e:
        stderr_msg = e.stderr.decode(errors="replace") if e.stderr else "No stderr output"
        logger.error(f"FFmpeg normalization failed: {stderr_msg}")
        raise RuntimeError(f"Failed to normalize audio: {stderr_msg}")


def get_audio_duration(file_path: str) -> float:
    """Returns duration of audio in seconds using ffprobe."""
    _check_ffmpeg()
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Audio file not found: {file_path}")

    cmd = [
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of",
        "default=noprint_wrappers=1:nokey=1", file_path
    ]

    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            stderr_msg = result.stderr.strip() if result.stderr else "Unknown error"
            raise RuntimeError(f"ffprobe failed (exit {result.returncode}): {stderr_msg}")

        stdout = result.stdout.strip()
        if not stdout:
            raise RuntimeError(f"ffprobe returned empty duration for: {file_path}")

        duration = float(stdout)
        logger.info(f"Audio duration: {duration:.1f}s ({duration / 60:.1f} min)")
        return duration
    except ValueError:
        raise RuntimeError(f"Could not parse audio duration from ffprobe output: '{result.stdout.strip()}'")


def chunk_audio(input_path: str, chunk_duration_sec: int = None, output_dir: str = "chunks") -> list[str]:
    """
    Splits audio into chunks of `chunk_duration_sec` seconds.
    Returns list of chunk file paths.
    """
    if chunk_duration_sec is None:
        chunk_duration_sec = CHUNK_DURATION_SEC

    duration = get_audio_duration(input_path)
    if duration <= chunk_duration_sec:
        logger.info(f"Audio duration ({duration:.1f}s) <= chunk size ({chunk_duration_sec}s). No chunking needed.")
        return [input_path]

    # Clean up old chunks before writing new ones
    if os.path.exists(output_dir):
        for f in os.listdir(output_dir):
            if f.startswith("chunk_"):
                old_path = os.path.join(output_dir, f)
                os.remove(old_path)
                logger.debug(f"Removed old chunk: {old_path}")

    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"Chunking audio into {chunk_duration_sec}s segments in '{output_dir}'.")

    output_pattern = os.path.join(output_dir, "chunk_%03d.wav")
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-f", "segment", "-segment_time", str(chunk_duration_sec),
        "-c", "copy", output_pattern
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as e:
        stderr_msg = e.stderr.decode(errors="replace") if e.stderr else "No stderr output"
        logger.error(f"FFmpeg chunking failed: {stderr_msg}")
        raise RuntimeError(f"Failed to chunk audio: {stderr_msg}")

    chunks = sorted([os.path.join(output_dir, f) for f in os.listdir(output_dir) if f.startswith("chunk_")])
    logger.info(f"Created {len(chunks)} chunks.")
    return chunks
