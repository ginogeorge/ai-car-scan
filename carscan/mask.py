"""Hide a car's identity in text: full 17-character VINs, and values that follow the word "plate".

It works on text only. Screenshots are never masked, and a VIN split by spaces or dashes is not recognised.
"""
import re

# A VIN is 17 characters and never uses I, O or Q. Require a digit and a letter so plain words and long numbers pass.
VIN = re.compile(r"(?:(?<![A-Za-z0-9])|(?<=VIN)|(?<=vin))(?=[A-Za-z0-9]*[0-9])(?=[A-Za-z0-9]*[A-Za-z])"
                 r"[A-HJ-NPR-Za-hj-npr-z0-9]{17}(?![A-Za-z0-9])")
PLATE = re.compile(r"\b(plate\b(?:\s+(?:no|number)\b)?(?:\s*[:=#|]\s*|\W*(?=[^\n]*\d)))[^\n]+", re.I)
PLATE_LABEL = re.compile(r"\bplate\b(?:\s+(?:no|number)\b)?\W*$", re.I)


def strings(value):
    """Every piece of text inside a JSON value, keys included."""
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in [str(k), *strings(v)]]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return [str(value)]


def has_vin(value):
    return any(VIN.search(s) for s in strings(value))


def mask(text):
    return PLATE.sub(r"\1[PLATE]", VIN.sub("[VIN]", str(text)))


def mask_lines(lines):
    """Mask a list of screen texts. A value that follows a bare "plate" label is hidden too."""
    out, after_label = [], False
    for line in lines:
        out.append("[PLATE]" if after_label and line.strip() else mask(line))
        after_label = bool(PLATE_LABEL.search(line))
    return out
