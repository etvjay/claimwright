#!/usr/bin/env python3
"""Record the demo as a video, from the run itself rather than from a drawing of it.

`demo/run.sh` runs in a tmux session at a fixed size; the pane is captured as text a few times a
second, and each distinct frame is rendered to an image and encoded with ffmpeg. What a viewer
sees is the output the demo actually produced, at the pace it produced it — there is no script for
this video anywhere, which is the point: a transcript can be edited, a recording of the run cannot.

Needs: tmux, ffmpeg, Pillow, and a font. Prints one line per stage and the paths it wrote.

Usage:
    python3 eval/record_demo.py            # writes demo/demo.mp4 and demo/demo.poster.png
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "demo"
SESSION = "realm-demo-recording"
SIZE = (120, 34)          # tmux pane, columns x rows
FPS = 4
FRAME = (1200, 660)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_SIZE = 15


def tmux(*args, check=True):
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=check)


def record(timeout=420.0):
    tmux("kill-session", "-t", SESSION, check=False)
    tmux("new-session", "-d", "-s", SESSION, "-x", str(SIZE[0]), "-y", str(SIZE[1]))
    # The run needs the pinned toolchain on PATH exactly as a developer would have it.
    tmux("send-keys", "-t", SESSION,
         f"cd {ROOT} && sh demo/run.sh; printf '\\n=== recording ends ===\\n'", "Enter")
    frames, last, started, finished = [], None, time.time(), False
    while time.time() - started < timeout:
        pane = tmux("capture-pane", "-p", "-t", SESSION, check=False).stdout
        if pane != last:
            frames.append((time.time() - started, pane))
            last = pane
        # The marker is also inside the command line typed into the pane, so it counts only when
        # it arrives as its own line of output.
        if any(line.strip() == "=== recording ends ===" for line in pane.splitlines()) and not finished:
            finished = True
            break
        time.sleep(1.0 / FPS)
    tmux("kill-session", "-t", SESSION, check=False)
    if not frames:
        raise SystemExit("the demo produced no output to record")
    return frames, finished


def render(frames, directory):
    font = ImageFont.truetype(FONT, FONT_SIZE)
    directory.mkdir(parents=True, exist_ok=True)
    for index, (_, pane) in enumerate(frames):
        image = Image.new("RGB", FRAME, (12, 15, 20))
        draw = ImageDraw.Draw(image)
        for row, line in enumerate(pane.splitlines()[:SIZE[1]]):
            draw.text((16, 12 + row * (FONT_SIZE + 4)), line, font=font, fill=(228, 233, 240))
        image.save(directory / f"f{index:05d}.png")
    return len(frames)


def encode(frames, directory):
    """Hold each captured frame for as long as it was on screen, then encode at a fixed rate.

    The frames are expanded to a constant rate rather than handed to the concat demuxer: image
    demuxing is where the duration list quietly produces a zero-frame file, and a video that
    exists but contains nothing is the worst possible artefact for a page that says "watch it".
    """
    movie = OUT / "demo.mp4"
    expanded = directory / "held"
    expanded.mkdir(parents=True, exist_ok=True)
    rate = 10
    index = 0
    for position, (stamp, _) in enumerate(frames):
        end = frames[position + 1][0] if position + 1 < len(frames) else stamp + 1.2
        held = max(1, round((end - stamp) * rate))
        source = directory / f"f{position:05d}.png"
        for _ in range(held):
            target = expanded / f"h{index:05d}.png"
            if not target.exists():
                target.symlink_to(source)
            index += 1
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(rate),
                    "-i", str(expanded / "h%05d.png"), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(movie)], check=True)
    poster = OUT / "demo.poster.png"
    shutil.copyfile(directory / f"f{len(frames) - 1:05d}.png", poster)
    # What was measured, beside the file it describes, tied to it by digest so the numbers cannot
    # outlive the video they came from.
    import hashlib
    facts = {"frames": index, "rate": rate, "bytes": movie.stat().st_size,
             "sha256": hashlib.sha256(movie.read_bytes()).hexdigest(),
             "captured": len(frames), "recorder": "eval/record_demo.py"}
    (OUT / "demo.json").write_text(json.dumps(facts, indent=2) + "\n")
    return movie, poster


def main():
    started = time.time()
    frames, finished = record()
    print(f"recorded {len(frames)} distinct frames in {time.time() - started:.0f}s "
          f"({'the run finished' if finished else 'TIMEOUT'})")
    scratch = pathlib.Path("/tmp/realm-demo-frames")
    shutil.rmtree(scratch, ignore_errors=True)
    count = render(frames, scratch)
    movie, poster = encode(frames, scratch)
    seconds = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                              "-show_entries", "stream=nb_read_frames", "-of",
                              "default=nw=1:nk=1", str(movie)],
                             capture_output=True, text=True).stdout.strip() or "0"
    print(f"rendered {count} frames -> {movie.relative_to(ROOT)} "
          f"({movie.stat().st_size // 1024} KB, {int(seconds)} frames) and "
          f"{poster.relative_to(ROOT)}")
    shutil.rmtree(scratch, ignore_errors=True)
    return 0 if finished else 1


if __name__ == "__main__":
    raise SystemExit(main())
