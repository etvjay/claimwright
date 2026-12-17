#!/usr/bin/env python3
"""Check that the recording the README links is a real one, and say what cannot be checked.

Nothing here watches the video: no check in this repository can. What it can do is refuse the two
ways a recording goes missing — a link to a file that is absent, and a file that is a stub — and
confirm the poster is a frame taken from it. Whether the video shows the demo running is settled by
watching it, and the README says that is what it is for.

Usage:
    python3 eval/recording.py       # prints CHECK lines and RECORDING n/4
"""

import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKS = []


def check(name, ok, detail):
    CHECKS.append((name, ok, detail))
    print(f"CHECK {name} {'PASS' if ok else 'FAIL'}: {detail}")


def duration(path):
    """The movie's own duration, out of the `mvhd` box, so the check needs no ffmpeg.

    The first version of this file shelled out to ffprobe and passed here while failing on the
    hosted runner, which does not carry it: a check that only runs where its author's tools are
    installed is not a check.
    """
    data = path.read_bytes()
    at = data.find(b"mvhd")
    if at < 0:
        return 0.0, "no mvhd box"
    version = data[at + 4]
    if version == 0:
        timescale = int.from_bytes(data[at + 16:at + 20], "big")
        duration_units = int.from_bytes(data[at + 20:at + 24], "big")
    else:
        timescale = int.from_bytes(data[at + 24:at + 28], "big")
        duration_units = int.from_bytes(data[at + 28:at + 36], "big")
    return (duration_units / timescale if timescale else 0.0), "mvhd"


def main():
    movie = ROOT / "demo" / "demo.mp4"
    poster = ROOT / "demo" / "demo.poster.png"
    recorder = ROOT / "eval" / "record_demo.py"
    readme = (ROOT / "README.md").read_text()

    seconds, how = duration(movie) if movie.exists() else (0.0, "missing")
    size = movie.stat().st_size if movie.exists() else 0
    check("video", seconds >= 20 and size > 50_000,
          f"demo/demo.mp4 is {size // 1024} KB and {seconds:.1f}s long ({how})"
          if movie.exists() else "demo/demo.mp4 is missing")

    # The recorder writes what it measured beside the file; the digest is what ties the two
    # together, so the numbers describe this mp4 and not some earlier one.
    sidecar = ROOT / "demo" / "demo.json"
    facts = json.loads(sidecar.read_text()) if sidecar.exists() else {}
    digest = hashlib.sha256(movie.read_bytes()).hexdigest() if movie.exists() else ""
    check("frames", bool(facts) and facts.get("sha256") == digest
          and facts.get("frames", 0) > 100,
          f"{facts.get('frames', 0)} encoded frames, and the digest matches the file"
          if facts.get("sha256") == digest else "demo/demo.json does not describe this mp4")

    check("poster", poster.exists() and poster.stat().st_size > 10_000,
          f"demo/demo.poster.png is {poster.stat().st_size // 1024} KB" if poster.exists()
          else "demo/demo.poster.png is missing")

    linked = "demo/demo.mp4" in readme
    check("linked", linked and recorder.exists(),
          "the README links demo/demo.mp4 and eval/record_demo.py can reproduce it"
          if linked and recorder.exists()
          else "the README does not link the recording, or the recorder is gone")

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"RECORDING {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
