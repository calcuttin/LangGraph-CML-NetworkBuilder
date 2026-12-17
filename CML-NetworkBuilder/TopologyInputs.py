"""Input handling shared by the topology builder's Streamlit forms."""

import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


_DEVICE = re.compile(r"\s+(?:router|switch|firewall|device|computer|server|host)", re.I)
_NODE = re.compile(r"[\s-]+(?:node|device|equipment)", re.I)


def device_count(text):
    """Prefer a device count, then a node count, then the first number."""
    first = node = None
    # Consume each digit run once. Check its suffix only at the end of the run.
    for number in re.finditer(r"\d+", text):
        if first is None:
            first = number
        if _DEVICE.match(text, number.end()):
            break
        if node is None and _NODE.match(text, number.end()):
            node = number
    else:
        number = node or first

    # Automatic templates may generate a full mesh, with quadratic link counts.
    if number is None or number.end() - number.start() > 3:
        return None
    return int(number.group())


def save_topology(directory, name, model):
    """Write one JSON file in a fixed application directory, preserving overwrite."""
    if directory not in ("custom_templates", "saved_models"):
        raise ValueError("Unknown topology directory.")
    name = name.strip()
    if not re.fullmatch(r"[\w-][\w .-]{0,99}", name):
        raise ValueError(
            "Use 1–100 letters, digits, underscores, spaces, dots or hyphens. "
            "Start with a letter, digit, underscore or hyphen."
        )

    folder = Path(directory)
    folder.mkdir(exist_ok=True)
    target = folder / f"{name}.json"
    if folder.is_symlink() or target.is_symlink() or target.resolve().parent != folder.resolve():
        raise ValueError("Choose a regular file in the topology directory.")

    # Replace the directory entry instead of following an existing file link.
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False)
    try:
        with temp:
            json.dump(model, temp, indent=4)
        os.replace(temp.name, target)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    return target
