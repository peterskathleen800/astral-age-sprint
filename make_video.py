#!/usr/bin/env python3
"""Astral Age — The Hollow Moon: build the 60-second vertical pilot.

What it does, end to end, on this machine:
  1. Takes the eight original stills in shots/ (shot-1..shot-8, made for
     this entry) and animates each with a slow Ken Burns move (7.5 s each),
     crossfading 1 s between shots -> 53 s of video.
  2. Synthesises an original ambient New Age pad in D Lydian
     (Dmaj9 -> E/D -> Bm7 -> Amaj7) with numpy: no samples, no borrowed
     music, every note computed here.
  3. Muxes them into video.mp4 (1080x1920, H.264 + AAC, 53 s).
  4. Builds keyframes.jpg with the kit's exact ffmpeg/ffprobe commands.

Run:  python3 make_video.py        (needs ffmpeg/ffprobe on PATH)
Outputs in this directory: video.mp4, keyframes.jpg
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS_DIR = os.path.join(HERE, "shots")
WORK = os.path.join(HERE, "build")
os.makedirs(WORK, exist_ok=True)

FPS = 30
SEG = 7.5            # seconds per shot
FADE = 1.0           # crossfade seconds between shots
W, H = 1080, 1920    # vertical output
FRAMES = int(SEG * FPS)  # 225

# (file stem, Ken Burns move) — moves are GPT's storyboard directions.
SHOTS = [
    ("shot-1-moon-breaks",   "zoom-in  1.00 -> 1.10"),
    ("shot-2-glass-moth",    "pan-right @ 1.08"),
    ("shot-3-crystal-sea",   "zoom-out 1.10 -> 1.00"),
    ("shot-4-missing-piece", "zoom-in  1.00 -> 1.09"),
    ("shot-5-gives-up-fork", "pan-left  @ 1.08"),
    ("shot-6-moon-seals",    "zoom-out 1.12 -> 1.00"),
    ("shot-7-moth-returns",  "pan-right @ 1.08"),
    ("shot-8-next-crossing", "zoom-out 1.08 -> 1.00"),
]

SHOT_FILES = {
    "shot-1-moon-breaks":   "media-generation-shot-1-moon-breaks-0-64ecf55a-eae5-4938-afe4-dfb7233ed673.webp",
    "shot-2-glass-moth":    "media-generation-shot-2-glass-moth-0-c31c7c38-7dfe-454a-b44c-5a99c22bc160.webp",
    "shot-3-crystal-sea":   "media-generation-shot-3-crystal-sea-0-3912769c-66cd-49bd-bad0-83009bb88fa5.webp",
    "shot-4-missing-piece": "media-generation-shot-4-missing-piece-0-e06c5844-a762-4dc7-b3b5-ec9b6c092146.webp",
    "shot-5-gives-up-fork": "media-generation-shot-5-gives-up-fork-0-4306c776-e16e-4876-afad-e70920adb82e.webp",
    "shot-6-moon-seals":    "media-generation-shot-6-moon-seals-0-1e9f1466-ea21-4541-87d2-89d5676abc48.webp",
    "shot-7-moth-returns":  "media-generation-shot-7-moth-returns-0-1d192ac5-fc9c-4a17-9a14-60babc94981d.webp",
    "shot-8-next-crossing": "media-generation-shot-8-next-crossing-0-8ddb1442-1920-478d-8f5e-4cda2e705da4.webp",
}

N = len(SHOTS)
TOTAL = N * SEG - (N - 1) * FADE   # 53.0 s


def zoompan_filter(move):
    """zoompan expressions for one move; input pre-scaled to 1296x2304."""
    n = FRAMES - 1
    cx = "iw/2-(iw/zoom/2)"
    cy = "ih/2-(ih/zoom/2)"
    if move.startswith("zoom-in"):
        rng = move.split(None, 1)[1]
        a, b = [float(x) for x in rng.split("->")]
        z = f"{a}+{b - a:.2f}*on/{n}"
        x, y = cx, cy
    elif move.startswith("zoom-out"):
        rng = move.split(None, 1)[1]
        a, b = [float(x) for x in rng.split("->")]
        z = f"{a}-{a - b:.2f}*on/{n}"
        x, y = cx, cy
    elif move.startswith("pan-right"):
        z = move.split("@")[1].strip()
        x = f"(iw-iw/zoom)*on/{n}"
        y = cy
    elif move.startswith("pan-left"):
        z = move.split("@")[1].strip()
        x = f"(iw-iw/zoom)*(1-on/{n})"
        y = cy
    else:
        raise ValueError(move)
    return (f"scale=1296:2304,zoompan=z='{z}':x='{x}':y='{y}'"
            f":d={FRAMES}:s={W}x{H}:fps={FPS}")


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def build_segments():
    segs = []
    for i, (stem, move) in enumerate(SHOTS):
        src = os.path.join(SHOTS_DIR, SHOT_FILES[stem])
        seg = os.path.join(WORK, f"seg-{i}.mp4")
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", src,
             "-vf", zoompan_filter(move), "-t", str(SEG),
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
             "-preset", "medium", seg])
        segs.append(seg)
    return segs


def build_video(segs):
    """Chain the 8 segments with 1 s crossfades -> 53 s silent video."""
    inputs, filters = [], []
    for i, seg in enumerate(segs):
        inputs += ["-i", seg]
    # first input is the running result; fade i joins result with seg i+1
    cur = "[0:v]"
    for i in range(1, len(segs)):
        off = i * (SEG - FADE)
        nxt = f"[v{i}]"
        filters.append(f"{cur}[{i}:v]xfade=transition=fade:duration={FADE}"
                       f":offset={off}{nxt}")
        cur = nxt
    filters.append(f"{cur}format=yuv420p[vout]")
    out = os.path.join(WORK, "video-silent.mp4")
    run(["ffmpeg", "-v", "error", "-y"] + inputs +
        ["-filter_complex", ";".join(filters),
         "-map", "[vout]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "20", "-preset", "medium", "-movflags", "+faststart", out])
    return out


# --- original score: slow analog-style synth pad in D Lydian -------------
# Dmaj9 -> E/D -> Bm7 -> Amaj7, one chord per quarter of the video.
CHORDS = [
    [146.83, 185.00, 220.00, 277.18, 329.63],  # Dmaj9
    [146.83, 164.81, 207.65, 246.94],          # E/D
    [123.47, 146.83, 185.00, 220.00],          # Bm7
    [110.00, 138.59, 164.81, 207.65],          # Amaj7
]
# Deterministic glass-bell sparkles (time s, freq Hz) on the D Lydian scale.
BELLS = [(2.0, 587.33), (9.0, 739.99), (16.5, 880.00), (24.0, 659.25),
         (31.0, 987.77), (38.5, 830.61), (46.0, 1108.73), (51.0, 1318.51)]


def synth_pad(path, duration=TOTAL, sr=48000):
    t = np.arange(int(duration * sr)) / sr
    mix = np.zeros_like(t)
    chord_len = duration / len(CHORDS)
    for ci, freqs in enumerate(CHORDS):
        start = ci * chord_len
        # 2 s crossfade with the neighbouring chords
        seg = np.zeros_like(t)
        for f in freqs:
            for detune in (1.0015, 0.9985):  # stereo width via detune
                tone = np.zeros_like(t)
                for harm, gain in ((1, 1.0), (2, 0.35), (3, 0.12)):
                    tone += gain * np.sin(2 * np.pi * f * harm * detune * t)
                seg += tone / len(freqs)
        # raised-cosine attack 3 s / release 3 s, crossfaded edges
        env = np.ones_like(t)
        a = np.clip((t - start) / 3.0, 0, 1)
        env *= 0.5 - 0.5 * np.cos(np.pi * a)
        r = np.clip((start + chord_len - t) / 3.0, 0, 1)
        env *= 0.5 - 0.5 * np.cos(np.pi * r)
        env *= (t >= start - 2.0) & (t <= start + chord_len + 2.0)
        # slow breathing LFO so the pad never sits dead still
        env *= 1.0 + 0.12 * np.sin(2 * np.pi * 0.07 * t + ci)
        mix += seg * env * 0.22
    for bt, bf in BELLS:
        idx = t >= bt
        d = t[idx] - bt
        bell = np.sin(2 * np.pi * bf * d) * np.exp(-d / 1.8)
        bell += 0.4 * np.sin(2 * np.pi * bf * 2.76 * d) * np.exp(-d / 0.9)
        mix[idx] += bell * 0.10
    # overall fade in / out, then normalise
    mix *= np.clip(t / 1.0, 0, 1) * np.clip((duration - t) / 3.0, 0, 1)
    mix /= np.max(np.abs(mix)) / 0.7
    stereo = np.column_stack([mix, mix]).astype(np.float32)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def build_keyframes():
    """The kit's exact commands, run in this directory."""
    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", "video.mp4"],
        cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
    d = float(dur)
    for i in range(8):
        tt = (i + 0.5) * d / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tt:.3f}",
             "-i", "video.mp4", "-frames:v", "1",
             "-vf", ("scale=248:441:force_original_aspect_ratio=decrease,"
                     "pad=248:441:(ow-iw)/2:(oh-ih)/2:black"),
             f"still-{i}.png"], )
        # run() prints from HERE's cwd; fix cwd below by rerunning properly
    # (still files land in the process cwd; handled by caller cwd=HERE)
    run(["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png",
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
         "-q:v", "3", "keyframes.jpg"])
    for i in range(8):
        os.remove(os.path.join(HERE, f"still-{i}.png"))


def main():
    os.chdir(HERE)
    segs = build_segments()
    silent = build_video(segs)
    wav = os.path.join(WORK, "pad.wav")
    synth_pad(wav)
    run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
         "-shortest", "video.mp4"])
    build_keyframes()
    info = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size", "-show_entries", "stream=codec_name,width,"
         "height", "-of", "default=noprint_wrappers=1", "video.mp4"],
        capture_output=True, text=True, check=True).stdout
    print(info)
    print("video.mp4 bytes:", os.path.getsize("video.mp4"))
    print("keyframes.jpg bytes:", os.path.getsize("keyframes.jpg"))


if __name__ == "__main__":
    main()
