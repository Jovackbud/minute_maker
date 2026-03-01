"""
Crypto utilities — AES-256 encrypted audit logging.
Fixes C2: Audit log was plaintext, now uses Fernet (AES-128-CBC under the hood via cryptography lib).
For true AES-256-GCM, we use the hazmat primitives.
"""
import hashlib
import json
import os
import base64
import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .logger import get_logger

logger = get_logger("crypto")

# --- Key management ---
# The encryption key is derived once per install and stored in a local keyfile.
# In production, this should use the OS keychain (keyring lib). For now, file-based.
_KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".audit_key")

def _get_or_create_key() -> bytes:
    """Load or generate a 256-bit AES key for audit log encryption."""
    key_path = os.path.normpath(_KEY_FILE)
    if os.path.exists(key_path):
        with open(key_path, "rb") as f:
            key = f.read()
            if len(key) == 32:
                return key
            logger.warning("Corrupt audit key file, regenerating.")
    # Generate a new 256-bit key
    key = AESGCM.generate_key(bit_length=256)
    with open(key_path, "wb") as f:
        f.write(key)
    logger.info("Generated new AES-256 audit encryption key.")
    return key

def hash_string(text: str) -> str:
    """Returns SHA-256 hash of a string to avoid storing plaintext PII in logs."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def _encrypt_line(plaintext: str, key: bytes) -> str:
    """Encrypt a single log line with AES-256-GCM. Returns base64(nonce + ciphertext)."""
    aesgcm = AESGCM(key)
    nonce = secrets.token_bytes(12)  # 96-bit nonce for GCM
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    # Store as base64 for safe text-file storage
    return base64.b64encode(nonce + ciphertext).decode("ascii")

def _decrypt_line(encrypted_b64: str, key: bytes) -> str:
    """Decrypt a single log line."""
    raw = base64.b64decode(encrypted_b64)
    nonce = raw[:12]
    ciphertext = raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


class AuditLogger:
    """Encrypted audit log that stores hashed original values with their redaction reasons.
    
    Each line in the log file is an AES-256-GCM encrypted JSON object.
    """
    def __init__(self, log_path: str = "redaction_audit.enc"):
        self.log_path = log_path
        self._key = _get_or_create_key()
        logger.info(f"AuditLogger initialized (encrypted) -> {log_path}")

    def log_redaction(self, original_text: str, reason: str, replacement: str):
        """Append an encrypted, hashed redaction event to the log."""
        hashed_orig = hash_string(original_text)
        entry = json.dumps({
            "hashed_original": hashed_orig,
            "reason": reason,
            "replacement": replacement
        })
        encrypted = _encrypt_line(entry, self._key)
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write(encrypted + '\n')

    def read_log(self) -> list[dict]:
        """Decrypt and return all audit entries (for user review only)."""
        if not os.path.exists(self.log_path):
            return []
        entries = []
        with open(self.log_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    decrypted = _decrypt_line(line, self._key)
                    entries.append(json.loads(decrypted))
                except Exception as e:
                    logger.warning(f"Failed to decrypt audit entry: {e}")
        return entries

    def clear_log(self):
        if os.path.exists(self.log_path):
            os.remove(self.log_path)
            logger.info(f"Cleared audit log at {self.log_path}")
