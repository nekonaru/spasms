"""Per-recipient message rendering for contact-list broadcasts.

A template may contain ``{nama}`` (the contact name, empty when unknown) and
``{nomor}`` (the normalized number). Substitution is a single pass, so text
inserted for one placeholder is never scanned again. Unknown placeholders
are left untouched.
"""

import re

PLACEHOLDERS = ("nama", "nomor")
_PLACEHOLDER_RE = re.compile(r"\{(nama|nomor)\}")


def render_message(template: str, number: str, name: str = "") -> str:
    values = {"nama": name, "nomor": number}
    return _PLACEHOLDER_RE.sub(lambda match: values[match.group(1)], template)
