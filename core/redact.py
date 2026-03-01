"""
PII Redaction — Regex + spaCy NER.
"""
import re
import spacy
from config import SPACY_MODEL, AUDIT_LOG_PATH
from utils.logger import get_logger
from utils.crypto import AuditLogger

logger = get_logger("core.redact")

# --- Regex patterns with word boundaries to reduce false positives ---
EMAIL_REGEX = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w{2,}\b")
PHONE_REGEX = re.compile(
    r"\b(?:\+\d{1,2}\s?)?"
    r"(?:\(?\d{3}\)?[\s.\-])"
    r"\d{3}[\s.\-]?\d{4}\b"
)
SSN_REGEX = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


class Redactor:
    def __init__(self, spacy_model: str = None):
        model_name = spacy_model or SPACY_MODEL
        logger.info(f"Loading spaCy NER model '{model_name}'...")
        try:
            self.nlp = spacy.load(model_name)
        except OSError:
            logger.error(
                f"SpaCy model {model_name} not found. "
                f"Run: python -m spacy download {model_name}"
            )
            raise
        self.audit = AuditLogger(AUDIT_LOG_PATH)
        logger.info("Redactor initialized.")

    def redact_text(self, text: str) -> str:
        """
        Applies regex + NER redaction in a single coordinated pass.
        1. Collect ALL replacement spans from both regex and NER on the ORIGINAL text.
        2. Merge overlapping spans.
        3. Apply replacements right-to-left so character offsets stay valid.
        """
        spans = []

        # --- Regex spans ---
        for match in EMAIL_REGEX.finditer(text):
            spans.append((match.start(), match.end(), "[REDACTED_EMAIL]", match.group(0), "EMAIL_REGEX"))

        for match in PHONE_REGEX.finditer(text):
            spans.append((match.start(), match.end(), "[REDACTED_PHONE]", match.group(0), "PHONE_REGEX"))

        for match in SSN_REGEX.finditer(text):
            spans.append((match.start(), match.end(), "[REDACTED_SSN]", match.group(0), "SSN_REGEX"))

        # --- NER spans (run on ORIGINAL text) ---
        doc = self.nlp(text)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                spans.append((ent.start_char, ent.end_char, "[REDACTED_PERSON]", ent.text, "NER_PERSON"))
            elif ent.label_ == "ORG" and len(ent.text) > 2:
                spans.append((ent.start_char, ent.end_char, "[REDACTED_ORG]", ent.text, "NER_ORG"))

        if not spans:
            logger.info("No PII found to redact.")
            return text

        # Merge overlapping/contained spans — keep the longest match
        spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
        merged = [spans[0]]
        for span in spans[1:]:
            prev = merged[-1]
            if span[0] < prev[1]:
                if (span[1] - span[0]) > (prev[1] - prev[0]):
                    merged[-1] = span
            else:
                merged.append(span)

        # Apply right-to-left so offsets remain valid
        merged.sort(key=lambda s: s[0], reverse=True)
        redacted = text
        for start, end, tag, orig, reason in merged:
            self.audit.log_redaction(orig, reason, tag)
            redacted = redacted[:start] + tag + redacted[end:]

        redaction_count = len(merged)
        logger.info(f"Text redaction complete. {redaction_count} PII item(s) redacted.")
        return redacted
