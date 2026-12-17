"""Input handling shared by the topology builder's Streamlit forms."""

import json
import os
from pathlib import Path
import re
from string import ascii_letters, digits
from tempfile import NamedTemporaryFile


_FILENAME_CHARS = {c: c for c in ascii_letters + digits + " _.-"}
_DEVICES = ("router", "switch", "firewall", "device", "computer", "server", "host")
_NODES = ("node", "device", "equipment")


def device_count(text):
    """Prefer a device count, then a node count, then the first number."""
    text = text.lower()
    first = node = None
    # Each number and the separators immediately after it are scanned once.
    for number in re.finditer(r"\d+", text):
        if first is None:
            first = number
        pos = number.end()
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos > number.end() and text.startswith(_DEVICES, pos):
            break
        while pos < len(text) and (text[pos].isspace() or text[pos] == "-"):
            pos += 1
        if node is None and pos > number.end() and text.startswith(_NODES, pos):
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
    if not 1 <= len(name) <= 100 or name.startswith("."):
        raise ValueError("Use 1–100 characters and do not start with a dot.")
    # Construct a single filename from an explicit alphabet. Reject unsupported
    # characters instead of discarding them and overwriting a different save.
    try:
        stem = "".join(_FILENAME_CHARS[c] for c in name)
    except KeyError:
        raise ValueError(
            "Use only ASCII letters, digits, spaces, underscores, dots or hyphens."
        ) from None

    folder = Path(directory)
    folder.mkdir(exist_ok=True)
    # Anchor the expected location before resolving the child directory.
    # A Windows junction redirects both the folder and its files together.
    expected = Path.cwd().resolve() / directory
    if folder.is_symlink() or folder.resolve(strict=True) != expected:
        raise ValueError("The topology directory must not be redirected.")

    target = folder / (stem + ".json")
    if target.is_symlink() or target.resolve().parent != expected:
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
