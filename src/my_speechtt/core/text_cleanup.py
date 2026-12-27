import re


def apply_custom_dictionary(text: str, replacements: dict[str, str]) -> str:
    """Replace whole-word matches case-insensitively using custom dictionary entries."""
    for wrong, right in replacements.items():
        if not wrong:
            continue
        pattern = r"\b" + re.escape(wrong) + r"\b"
        text = re.sub(pattern, right, text, flags=re.IGNORECASE)
    return text
