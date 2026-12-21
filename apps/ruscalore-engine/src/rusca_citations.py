# SPDX-License-Identifier: GPL-3.0-or-later
"""Cultural and documentary citation validation.
Copyright (C) 2026 Nunzio Curcuruto.
"""

import re


REFERENCE = r"(?:CF|CC|F)[1-9][0-9]*"
GROUP = re.compile(
    r"\[\s*(" + REFERENCE
    + r"(?:\s*,\s*" + REFERENCE + r")*)\s*\]"
)


def extract_references(text):
    return list(dict.fromkeys(
        reference
        for match in GROUP.finditer(text)
        for reference in re.findall(REFERENCE, match.group(1))
    ))


def validate_references(text, allowed):
    cited = extract_references(text)
    available = set(allowed)

    return {
        "cited": cited,
        "unknown": [ref for ref in cited if ref not in available],
        "valid": all(ref in available for ref in cited),
    }
