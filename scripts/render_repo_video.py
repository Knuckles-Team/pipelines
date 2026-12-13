#!/usr/bin/env python3
"""Render a repository's narrated explainer video from its committed source.

PIPE-PAGES-R068. The Pages deploy workflow opts into this renderer with the
``repo_video_enabled`` input; the renderer reads ``<content-source>/video/script.json``
(the narration, one sentence per beat) and ``<content-source>/video/scene.json``
(the title and palette), synthesizes the voice offline with a cached local model,
measures every beat from the synthesized audio, mixes a seeded music bed under it
and encodes 1920x1080 at 30 fps with FFmpeg. It refuses anything it cannot prove:
a missing model, an unreadable script, an empty sentence, an over-long video.

The heavy dependencies (kokoro-onnx, playwright) are imported inside the functions
that use them, so importing this module and running its pure functions -- the bound
tests -- needs neither, and no frame ever touches the network.

Usage:
  python scripts/render_repo_video.py --repo-root . --content-source docs \
      --out-dir video-artifacts --model-dir "$HOME/.cache/oc-video-models"
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SENTENCE_GAP_SECONDS = 0.24
TAIL_SECONDS = 1.0
SAMPLE_RATE = 24000
MIX_RATE = 48000
MAX_SENTENCES = 40
MAX_SECONDS = 600.0
BED_GAIN_DB = -14.0
WORD_WEIGHT_FLOOR = 1
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
MODEL_HINT = (
    "download the cached voice model once, then rerun: "
    f"curl -fL -o kokoro-v1.0.onnx {MODEL_URL}kokoro-v1.0.onnx and "
    f"curl -fL -o voices-v1.0.bin {MODEL_URL}voices-v1.0.bin"
)


class VideoRefusal(RuntimeError):
    """A refusal with the recovery hint for the person or workflow running this."""


def validate_script(data: object) -> list[dict]:
    """The sentence list of a script.json, or a refusal naming the first defect."""
    if not isinstance(data, dict):
        raise VideoRefusal("script.json must hold one JSON object")
    sentences = data.get("sentences")
    if not isinstance(sentences, list) or not sentences:
        raise VideoRefusal('script.json needs a non-empty "sentences" list')
    if len(sentences) > MAX_SENTENCES:
        raise VideoRefusal(f"script.json holds {len(sentences)} sentences; the ceiling is {MAX_SENTENCES}")
    checked: list[dict] = []
    for index, sentence in enumerate(sentences):
        if not isinstance(sentence, dict):
            raise VideoRefusal(f'sentence {index} must be an object with a "text" string')
        text = sentence.get("text")
        if not isinstance(text, str) or not text.strip():
            raise VideoRefusal(f'sentence {index} has an empty or non-string "text"')
        beat = sentence.get("beat")
        if beat is not None and not isinstance(beat, str):
            raise VideoRefusal(f'sentence {index} has a non-string "beat"')
        checked.append({"text": text.strip(), "beat": beat})
    return checked


def validate_scene(data: object) -> dict:
    """The title and palette of a scene.json, or a refusal naming the first defect."""
    if not isinstance(data, dict):
        raise VideoRefusal("scene.json must hold one JSON object")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise VideoRefusal('scene.json needs a non-empty "title" string')
    palette = data.get("palette")
    if not isinstance(palette, dict):
        raise VideoRefusal('scene.json needs a "palette" object')
    for key in ("bg1", "bg2", "accent", "subject", "text"):
        value = palette.get(key)
        if not isinstance(value, str) or not HEX_COLOR.match(value):
            raise VideoRefusal(f"palette[{key}] must be a #rrggbb hex color")
    return {"title": title.strip(), "palette": dict(palette)}


def word_spans(text: str, start: float, end: float) -> list[dict]:
    """Word times inside one sentence span, weighted by syllable count.

    The weight of a word is the number of vowel groups it holds, floored at one,
    so the highlight follows the spoken rhythm without a forced aligner.
    """
    words = text.split()
    if not words:
        return []
    weights = [max(WORD_WEIGHT_FLOOR, len(re.findall(r"[aeiouy]+", word.lower()))) for word in words]
    total = float(sum(weights))
    spans: list[dict] = []
    cursor = start
    for word, weight in zip(words, weights):
        span = (end - start) * weight / total
        spans.append({"word": word, "start": round(cursor, 4), "end": round(cursor + span, 4)})
        cursor += span
    return spans


def build_beats(sentences: list[dict], durations: list[float], gap: float) -> dict:
    """The beat table: one measured span per sentence with its word times."""
    if len(sentences) != len(durations):
        raise VideoRefusal("one measured duration is missing per sentence")
    for index, duration in enumerate(durations):
        if not math.isfinite(duration) or duration <= 0:
            raise VideoRefusal(f"the synthesized duration of sentence {index} is not positive")
    beats: list[dict] = []
    cursor = 0.0
    for sentence, duration in zip(sentences, durations):
        start = cursor
        end = cursor + duration
        beats.append(
            {
                "start": round(start, 4),
                "end": round(end, 4),
                "text": sentence["text"],
                "beat": sentence["beat"],
                "words": word_spans(sentence["text"], start, end),
            }
        )
        cursor = end + gap
    return {"duration": round(cursor - gap, 4), "sentences": beats}


def synth_bed(duration: float, sample_rate: int = MIX_RATE, bpm: float = 102.0, seed: int = 7) -> list[float]:
    """The music bed as a pure function of its arguments: seeded chords and plucks.

    Same arguments, same samples, every time; no clock and no unseeded randomness.
    """
    if duration <= 0:
        raise VideoRefusal("the bed duration must be positive")
    count = int(duration * sample_rate)
    beat = 60.0 / bpm
    rng = random.Random(seed)
    roots = (110.0, 87.31, 98.0, 82.41)
    scale = (0, 3, 5, 7, 10)
    plucks = [rng.choice(scale) for _ in range(int(math.ceil(duration / beat)) + 1)]
    samples = [0.0] * count
    for i in range(count):
        t = i / sample_rate
        chord = roots[int(t / (4 * beat)) % len(roots)]
        pad = (
            math.sin(2 * math.pi * chord * t)
            + 0.6 * math.sin(2 * math.pi * chord * 1.5 * t)
            + 0.4 * math.sin(2 * math.pi * chord * 2 * t)
        )
        samples[i] += 0.16 * pad * (0.7 + 0.3 * math.sin(2 * math.pi * 0.11 * t))
    for beat_index in range(int(math.ceil(duration / beat))):
        t0 = beat_index * beat
        freq = 440.0 * 2 ** ((12 + plucks[beat_index % len(plucks)]) / 12)
        start = int(t0 * sample_rate)
        end = min(count, int((t0 + 0.7) * sample_rate))
        for i in range(start, end):
            local = (i - start) / sample_rate
            samples[i] += 0.10 * math.sin(2 * math.pi * freq * local) * math.exp(-4.0 * local)
    fade = min(int(0.8 * sample_rate), count // 2)
    for i in range(fade):
        gain = i / fade
        samples[i] *= gain
        samples[count - 1 - i] *= gain
    return samples


def write_wav(path: Path, samples: list[float], sample_rate: int, channels: int = 1) -> None:
    """Write mono or stereo 16-bit PCM through the stdlib ``wave`` module."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(
            b"".join(int(max(-1.0, min(1.0, s)) * 32767).to_bytes(2, "little", signed=True) for s in samples)
        )


def frame_times(duration: float, fps: int) -> list[float]:
    """The capture times of one video, evenly spaced at ``fps``."""
    count = max(1, int(round(duration * fps)))
    return [i / fps for i in range(count)]


def manifest_for(scene: dict, beats: dict) -> dict:
    """What the scene page paints from: title, duration, measured beats, palette."""
    return {
        "title": scene["title"],
        "duration": beats["duration"] + TAIL_SECONDS,
        "beats": beats["sentences"],
        "palette": scene["palette"],
    }


def mix_args(vo: Path, bed: Path, out: Path) -> list[str]:
    """The FFmpeg argument list that mixes narration over the seeded bed."""
    return [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(vo),
        "-i",
        str(bed),
        "-filter_complex",
        f"[0:a]highpass=f=90[vo];[1:a]volume={BED_GAIN_DB:.1f}dB[bed];"
        "[vo][bed]amix=inputs=2:duration=longest:normalize=0[m];"
        "[m]alimiter=limit=0.97:level=false[out]",
        "-map",
        "[out]",
        "-ar",
        str(MIX_RATE),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out),
    ]


def encode_args(frames: int, fps: int, width: int, height: int, crf: int, audio: Path, out: Path) -> list[str]:
    """The FFmpeg argument list that encodes piped PNG frames with the mix."""
    return [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        str(audio),
        "-vf",
        f"scale={width}:{height}",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out),
    ]


def audit_args(pattern: str, out: Path, cols: int, rows: int) -> list[str]:
    """The FFmpeg argument list that tiles audit stills into one contact sheet."""
    if cols < 1 or rows < 1:
        raise VideoRefusal("the audit tile grid must be positive")
    return [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-framerate",
        "1",
        "-i",
        pattern,
        "-vf",
        f"scale=480:-2,tile={cols}x{rows}",
        "-frames:v",
        "1",
        str(out),
    ]


def poster_args(video: Path, out: Path, at: float) -> list[str]:
    """The FFmpeg argument list that lifts one frame as the poster."""
    return ["ffmpeg", "-y", "-v", "error", "-ss", f"{at}", "-i", str(video), "-frames:v", "1", str(out)]


def run(command: list[str]) -> None:
    """Run one FFmpeg (or other local tool) invocation, refusing with its stderr."""
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise VideoRefusal(f"{command[0]} failed: {result.stderr.strip()[-400:]}")


def synthesize(sentences: list[dict], voice: str, speed: int, model: Path, voices: Path, out_dir: Path) -> list[float]:
    """One measured duration per sentence, from the cached local voice model."""
    try:
        import numpy
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise VideoRefusal(f"the local voice engine is not importable: {exc}") from exc
    if not model.is_file() or not voices.is_file():
        raise VideoRefusal(f"the cached voice model is missing; {MODEL_HINT}")
    engine = Kokoro(str(model), str(voices))
    kokoro_speed = max(0.5, speed / 165.0)
    sentence_dir = out_dir / "sentences"
    sentence_dir.mkdir(parents=True, exist_ok=True)
    durations: list[float] = []
    for index, sentence in enumerate(sentences):
        samples, sample_rate = engine.create(sentence["text"], voice=voice, speed=kokoro_speed)
        pcm = (numpy.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
        write_wav(sentence_dir / f"s{index:03d}.wav", [v / 32767 for v in pcm], int(sample_rate))
        durations.append(len(pcm) / float(sample_rate))
    return durations


def narration_wav(durations: list[float], sentences: list[dict], gap: float, out_dir: Path) -> Path:
    """The concatenated narration, one sentence per measured span."""
    import numpy

    chunks: list = []
    sentence_dir = out_dir / "sentences"
    for index in range(len(sentences)):
        with wave.open(str(sentence_dir / f"s{index:03d}.wav"), "rb") as handle:
            frames = handle.readframes(handle.getnframes())
        chunks.append(numpy.frombuffer(frames, dtype="<i2"))
        if index + 1 < len(sentences):
            chunks.append(numpy.zeros(int(gap * SAMPLE_RATE), dtype="<i2"))
    mixed = numpy.concatenate(chunks).astype("<i2")
    path = out_dir / "narration.wav"
    write_wav(path, [v / 32767 for v in mixed], SAMPLE_RATE)
    return path


def render_scene(manifest: dict, template: Path, html: Path) -> Path:
    """The scene page: the template with the manifest embedded, no fetch needed."""
    text = template.read_text(encoding="utf-8")
    if "__MANIFEST_JSON__" not in text:
        raise VideoRefusal("the scene template lost its __MANIFEST_JSON__ token")
    html.write_text(text.replace("__MANIFEST_JSON__", json.dumps(manifest)), encoding="utf-8")
    return html


def capture(
    video_audio: Path | None,
    manifest: dict,
    template: Path,
    out_dir: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int,
    beats: dict,
    stills: Path | None,
) -> Path:
    """Capture every frame with a headless browser and encode with FFmpeg."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise VideoRefusal(f"playwright is not importable: {exc}") from exc
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise VideoRefusal("ffmpeg is missing; install it and rerun")
    html = render_scene(manifest, template, out_dir / "scene.html")
    out = out_dir / "final.mp4"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--force-color-profile=srgb", "--disable-lcd-text"])
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(html.as_uri())
        page.wait_for_function("window.__ASSETS_READY === true")
        if stills is not None:
            stills.mkdir(parents=True, exist_ok=True)
            for index, beat in enumerate(beats["sentences"]):
                page.evaluate("(t) => window.renderAtTime(t)", beat["start"] + 0.4)
                (stills / f"a{index:03d}.png").write_bytes(page.screenshot(type="png"))
        proc = subprocess.Popen(
            [ffmpeg, *encode_args(int(round(duration * fps)), fps, width, height, crf, video_audio, out)[1:]],
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert proc.stdin is not None
        for t in frame_times(duration, fps):
            page.evaluate("(t) => window.renderAtTime(t)", t)
            proc.stdin.write(page.screenshot(type="png"))
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        browser.close()
    if proc.wait() != 0:
        raise VideoRefusal(f"ffmpeg failed: {err.strip()[-400:]}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".", type=Path)
    parser.add_argument("--content-source", default="docs")
    parser.add_argument("--out-dir", default=Path("video-artifacts"), type=Path)
    parser.add_argument("--model-dir", default=Path.home() / ".cache/oc-video-models", type=Path)
    parser.add_argument("--model", default="kokoro-v1.0.onnx")
    parser.add_argument("--voices", default="voices-v1.0.bin")
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--speed", type=int, default=165)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument(
        "--validate-only", action="store_true", help="check the committed source and stop before synthesis"
    )
    args = parser.parse_args(argv)

    video_dir = args.repo_root / args.content_source / "video"
    script_path = video_dir / "script.json"
    scene_path = video_dir / "scene.json"
    if not script_path.is_file():
        print(f"render_repo_video: no {script_path}; nothing to render", file=sys.stderr)
        return 0
    try:
        sentences = validate_script(json.loads(script_path.read_text(encoding="utf-8")))
        scene = validate_scene(json.loads(scene_path.read_text(encoding="utf-8")))
    except (VideoRefusal, OSError, json.JSONDecodeError) as exc:
        hint = str(exc) if isinstance(exc, VideoRefusal) else f"the file is unreadable: {exc}"
        print(f"render_repo_video: {hint}", file=sys.stderr)
        return 2
    if args.validate_only:
        print(f"render_repo_video: {len(sentences)} sentences validated", file=sys.stderr)
        return 0

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    template = Path(__file__).resolve().parents[1] / "templates/video/explainer_scene.html"
    try:
        durations = synthesize(
            sentences, args.voice, args.speed, args.model_dir / args.model, args.model_dir / args.voices, out_dir
        )
        beats = build_beats(sentences, durations, SENTENCE_GAP_SECONDS)
        if beats["duration"] > MAX_SECONDS:
            raise VideoRefusal(f"the narration runs {beats['duration']}s; the ceiling is {MAX_SECONDS}s")
        write_wav(out_dir / "bed.wav", synth_bed(beats["duration"] + TAIL_SECONDS), MIX_RATE)
        narration = narration_wav(durations, sentences, SENTENCE_GAP_SECONDS, out_dir)
        mix = out_dir / "mix.wav"
        run(mix_args(narration, out_dir / "bed.wav", mix))
        video = capture(
            mix,
            manifest_for(scene, beats),
            template,
            out_dir,
            beats["duration"] + TAIL_SECONDS,
            args.fps,
            args.width,
            args.height,
            args.crf,
            beats,
            out_dir / "audit_stills",
        )
        stills = out_dir / "audit_stills"
        rows = max(1, math.ceil(len(beats["sentences"]) / 4))
        run(audit_args(str(stills / "a%03d.png"), out_dir / "audit.jpg", 4, rows))
        run(poster_args(video, out_dir / "poster.png", 2.5))
    except VideoRefusal as exc:
        print(f"render_repo_video: {exc}", file=sys.stderr)
        return 2
    print(f"render_repo_video: {video}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
