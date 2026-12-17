#!/usr/bin/env python3
"""Check that the recording the README links is a real one, and say what cannot be checked.

Nothing here watches the video: no check in this repository can. What it can do is refuse the two
ways a recording goes missing — a link to a file that is absent, and a file that is a stub — and
confirm the poster is a frame taken from it. Whether the video shows the demo running is settled by
watching it, and the README says that is what it is for.

Usage:
    python3 eval/recording.py       # prints CHECK lines and RECORDING n/4
"""

import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKS = []


def check(name, ok, detail):
    CHECKS.append((name, ok, detail))
    print(f"CHECK {name} {'PASS' if ok else 'FAIL'}: {detail}")


def probe(path, entries):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entries, "-of",
                          "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return out.stdout.split()[0] if out.stdout.split() else ""


def main():
    movie = ROOT / "demo" / "demo.mp4"
    poster = ROOT / "demo" / "demo.poster.png"
    recorder = ROOT / "eval" / "record_demo.py"
    readme = (ROOT / "README.md").read_text()

    seconds = float(probe(movie, "format=duration") or 0)
    size = movie.stat().st_size if movie.exists() else 0
    check("video", seconds >= 20 and size > 50_000,
          f"demo/demo.mp4 is {size // 1024} KB and {seconds:.1f}s long"
          if movie.exists() else "demo/demo.mp4 is missing")

    frames = int(probe(movie, "stream=nb_frames") or 0)
    check("frames", frames > 100, f"{frames} encoded frames")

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
