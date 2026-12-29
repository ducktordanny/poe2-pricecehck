#!/usr/bin/env python3
"""Watches the clipboard and prints one line each time a new PoE2 item is copied
in-game (Ctrl+C / Ctrl+Alt+C). The item text is saved to a file named on that line."""
import hashlib
import os
import subprocess
import time

OUT = os.path.expanduser("~/.cache/poe2-pricecheck/items")
os.makedirs(OUT, exist_ok=True)


def clipboard():
    try:
        return subprocess.run(["xclip", "-o", "-selection", "clipboard"],
                              capture_output=True, text=True, timeout=5).stdout
    except (subprocess.TimeoutExpired, OSError):
        return ""


last = clipboard()  # whatever is already there was copied before we started
while True:
    time.sleep(1)
    text = clipboard()
    if text == last or not text.startswith("Item Class:"):
        continue
    last = text
    lines = text.splitlines()
    name = " - ".join(l.strip() for l in lines[2:4] if l.strip() and set(l.strip()) != {"-"})
    path = os.path.join(OUT, hashlib.sha1(text.encode()).hexdigest()[:10] + ".txt")
    with open(path, "w") as f:
        f.write(text)
    print(f"NEW ITEM: {name} | {path}", flush=True)
