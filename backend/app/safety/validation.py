"""Validation helpers for untrusted external content."""


def validate_external_text(text: str) -> str:
    """Bound untrusted text and remove null/control bytes before extraction."""
    if not isinstance(text,str):raise ValueError("External content must be text")
    if len(text) > 100_000:
        raise ValueError("External text exceeds the 100,000 character limit.")
    return "".join(char for char in text if char in "\n\r\t" or ord(char)>=32).strip()
