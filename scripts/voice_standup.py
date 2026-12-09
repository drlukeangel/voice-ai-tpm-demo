"""Voice standup -> meeting note -> GitHub issues, all local except Claude.

Record a spoken standup (or read an audio or text file), transcribe it on your
own GPU with Whisper, save it as a dated Markdown note in docs/meetings, then
run Claude Code headless with the meeting-to-issues skill.

Mock project for an interview demo. No real company data.

Examples (run from the repo root):
  python scripts/voice_standup.py                       # record until Enter
  python scripts/voice_standup.py --audio standup.wav   # use a recording
  python scripts/voice_standup.py --text notes.txt      # skip Whisper (backup)
  python scripts/voice_standup.py --no-claude           # only write the note
  python scripts/voice_standup.py --speak               # read the summary back with Piper
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MEETINGS = REPO / "docs" / "meetings"
SAMPLE_RATE = 16_000


def record_until_enter() -> Path:
    """Record from the default mic until the user presses Enter."""
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    chunks: list = []

    def callback(indata, frames, time, status):  # noqa: ARG001
        chunks.append(indata.copy())

    print("Recording. Talk through the standup, then press Enter to stop.")
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=callback):
        input()
    audio = np.concatenate(chunks, axis=0) if chunks else np.zeros((1, 1), dtype="float32")
    out = Path(tempfile.gettempdir()) / f"standup-{dt.datetime.now():%Y%m%d-%H%M%S}.wav"
    sf.write(out, audio, SAMPLE_RATE)
    print(f"Saved audio to {out} ({len(audio) / SAMPLE_RATE:.0f} s)")
    return out


def add_cuda_dlls() -> None:
    """On Windows, let Python find the CUDA libraries installed by pip (nvidia-* wheels)."""
    if sys.platform != "win32":
        return
    try:
        import nvidia  # namespace package from the nvidia-* wheels
    except ImportError:
        return
    for base in nvidia.__path__:
        for sub in ("cublas", "cudnn"):
            for folder in (Path(base) / sub / "bin", Path(base) / sub / "lib"):
                if folder.is_dir():
                    os.add_dll_directory(str(folder))
                    os.environ["PATH"] = f"{folder};{os.environ.get('PATH', '')}"


def transcribe(audio: Path, model_name: str) -> str:
    """Transcribe with faster-whisper on the GPU, falling back to CPU."""
    add_cuda_dlls()
    from faster_whisper import WhisperModel

    def run(device: str, compute_type: str) -> str:
        model = WhisperModel(model_name, device=device, compute_type=compute_type)
        segments, _info = model.transcribe(str(audio), language="en", vad_filter=True)
        return "\n".join(seg.text.strip() for seg in segments if seg.text.strip())

    print(f"Transcribing with Whisper '{model_name}' on the GPU...")
    try:
        return run("cuda", "float16")
    except Exception as err:  # no CUDA, missing cuDNN, out of memory, etc.
        print(f"GPU failed ({err.__class__.__name__}: {err}). Falling back to CPU, this is slower.")
        return run("cpu", "int8")


def write_note(transcript: str, title: str, date: dt.date) -> Path:
    MEETINGS.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "standup"
    path = MEETINGS / f"{date.isoformat()}-{slug}.md"
    n = 2
    while path.exists():
        path = MEETINGS / f"{date.isoformat()}-{slug}-{n}.md"
        n += 1
    body = "\n".join(f"- {line}" for line in transcript.splitlines() if line.strip())
    path.write_text(
        "---\n"
        f"title: {title}\n"
        f"date: {date.isoformat()}\n"
        "type: standup\n"
        "source: voice transcript (local Whisper)\n"
        "processed: false\n"
        "---\n\n"
        f"# {title}, {date:%a %b} {date.day}\n\n"
        "## Transcript\n"
        f"{body}\n",
        encoding="utf-8",
    )
    print(f"Wrote {path.relative_to(REPO)}")
    return path


def run_claude(note: Path, auto: bool) -> str:
    claude = shutil.which("claude")
    if not claude:
        sys.exit("Claude Code CLI not found on PATH. Install it, then rerun, or use --no-claude.")
    rel = note.relative_to(REPO).as_posix()
    go = "Go ahead and create them without asking." if auto else "Show me the plan first."
    prompt = (
        f"Use the meeting-to-issues skill on {rel}. {go} "
        "End with a three-sentence spoken summary under a line that says SUMMARY:."
    )
    cmd = [
        claude, "-p", prompt,
        "--permission-mode", "acceptEdits",
        "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep",
        "Bash(gh issue:*)", "Bash(gh label:*)", "Bash(git status:*)", "Bash(git diff:*)",
    ]
    print("Running Claude Code with the meeting-to-issues skill...\n")
    result = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
    return result.stdout


def speak(text: str) -> None:
    """Read text aloud with Piper (local, free). Needs PIPER_MODEL set to a .onnx voice."""
    piper = shutil.which("piper")
    model = os.environ.get("PIPER_MODEL")
    if not piper or not model:
        print("Skipping read-back: install Piper and set PIPER_MODEL to a voice .onnx file.")
        return
    out = Path(tempfile.gettempdir()) / "standup-summary.wav"
    subprocess.run([piper, "--model", model, "--output_file", str(out)], input=text, text=True, check=True)
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(out), winsound.SND_FILENAME)
    else:
        player = shutil.which("aplay") or shutil.which("afplay")
        if player:
            subprocess.run([player, str(out)], check=False)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group()
    src.add_argument("--audio", type=Path, help="audio file to transcribe instead of recording")
    src.add_argument("--text", type=Path, help="text file to use as the transcript (skips Whisper)")
    p.add_argument("--title", default="Daily standup", help="meeting title (default: Daily standup)")
    p.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today(), help="YYYY-MM-DD")
    p.add_argument("--model", default=os.environ.get("WHISPER_MODEL", "large-v3"),
                   help="Whisper model (default large-v3; try medium or small on smaller GPUs)")
    p.add_argument("--no-claude", action="store_true", help="only write the note")
    p.add_argument("--plan-first", action="store_true", help="have Claude show the plan instead of creating issues")
    p.add_argument("--speak", action="store_true", help="read Claude's summary back with Piper")
    args = p.parse_args()

    if args.text:
        transcript = args.text.read_text(encoding="utf-8")
    else:
        audio = args.audio or record_until_enter()
        transcript = transcribe(audio, args.model)
    if not transcript.strip():
        sys.exit("Transcript is empty. Check the mic or the file.")
    print("\n--- transcript ---\n" + transcript + "\n------------------\n")

    note = write_note(transcript, args.title, args.date)
    if args.no_claude:
        return
    output = run_claude(note, auto=not args.plan_first)
    if args.speak:
        summary = output.split("SUMMARY:", 1)[-1].strip() if "SUMMARY:" in output else output[-600:]
        speak(summary)


if __name__ == "__main__":
    main()
