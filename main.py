#!/usr/bin/env python3
"""Entrypoint for predicted-stocks-week-01 (Harborline Steady Quality).

The grader sandbox has no network and no secrets, so this file does one
deterministic job: copy PREDICTED.json byte-for-byte to /output/.
Stdlib only, no network, no secrets. The live paper trading itself is
bot.py, run outside the sandbox against predicted.gg. Competition
deadline 2026-12-30T22:13:00Z (31 Dec 05:13 WIB).
"""
import os
import shutil
import sys


def locate():
    """Return the first PREDICTED.json that exists, or None."""
    spots = ["/bot/PREDICTED.json"]
    spots.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json"))
    spots.append(os.path.join(os.getcwd(), "PREDICTED.json"))
    for path in dict.fromkeys(spots):
        if os.path.isfile(path):
            return path
    return None


def main():
    src = locate()
    if src is None:
        print("PREDICTED.json missing", file=sys.stderr)
        return 1
    try:
        dest_dir = "/output"
        os.makedirs(dest_dir, exist_ok=True)
    except OSError:
        dest_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, "PREDICTED.json")
    with open(src, "rb") as fin, open(dest, "wb") as fout:
        shutil.copyfileobj(fin, fout, length=32768)
    if os.path.getsize(src) != os.path.getsize(dest):
        print("size mismatch after copy", file=sys.stderr)
        return 1
    print(f"PREDICTED.json copied to {dest} ({os.path.getsize(dest)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
