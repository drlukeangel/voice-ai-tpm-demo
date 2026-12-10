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
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

if __package__:
    from . import demo_state
else:
    import demo_state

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
    last_err: Exception | None = None
    for compute_type in ("float16", "int8"):
        try:
            return run("cuda", compute_type)
        except Exception as err:  # no CUDA, unsupported float16, missing cuDNN, OOM, etc.
            last_err = err
    print(f"GPU failed ({last_err.__class__.__name__}: {last_err}). Falling back to CPU, this is slower.")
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


def run_claude(note: Path, auto: bool, *, session_id: str | None = None,
               reply: str | None = None) -> str:
    claude = shutil.which("claude")
    if not claude:
        sys.exit("Claude Code CLI not found on PATH. Install it, then rerun, or use --no-claude.")
    rel = note.relative_to(REPO).as_posix()
    go = "Go ahead and create them without asking." if auto else (
        "Show me the plan first. Do not create or update issues, write a status report, "
        "mark the note processed, or commit or push until I explicitly request or approve that action. "
        "Ask any questions in your response; I can reply in the next turn."
    )
    summary_instruction = "End with a three-sentence spoken summary under a line that says SUMMARY:."
    prompt = (f"{reply}\n\n{summary_instruction}" if reply is not None else
              f"Use the meeting-to-issues skill on {rel}. {go} {summary_instruction}")
    cmd = [
        claude, "-p", prompt,
        "--permission-mode", "acceptEdits",
        "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep",
        "Bash(gh issue:*)", "Bash(gh label:*)", "Bash(git status:*)", "Bash(git diff:*)",
        "Bash(git branch --show-current)", "Bash(git remote -v)", "Bash(git rev-parse:*)",
        "Bash(git log:*)", "Bash(git show:*)",
        "Bash(git add -A)", "Bash(git commit -m:*)", "Bash(git push)",
        "Bash(python scripts/demo_state.py begin)", "Bash(python scripts/demo_state.py finish)",
        "Bash(python scripts/project_sync.py:*)",
    ]
    if session_id:
        cmd += ["--resume" if reply is not None else "--session-id", session_id]
    print("Running Claude Code with the meeting-to-issues skill...\n")
    try:
        result = subprocess.run(cmd, cwd=REPO, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8")
    except OSError as err:
        raise RuntimeError(f"Could not start Claude: {err}") from err
    print(result.stdout)
    if result.returncode != 0:
        raise RuntimeError(f"Claude failed (exit {result.returncode}): {result.stderr.strip()}")
    return result.stdout


def speak_summary(output: str) -> None:
    summary = output.split("SUMMARY:", 1)[-1].strip() if "SUMMARY:" in output else output[-600:]
    if summary:
        try:
            speak(summary)
        except (OSError, subprocess.CalledProcessError) as err:
            print(f"Read-back failed: {err}. The text response is still available above.", file=sys.stderr)


def run_plan_conversation(note: Path, spoken: bool) -> None:
    """Keep terminal replies attached to this plan's persisted Claude session."""
    session_id = str(uuid.uuid4())
    print(f"Claude session: {session_id}")
    try:
        output = run_claude(note, auto=False, session_id=session_id)
    except RuntimeError as err:
        sys.exit(str(err))
    except KeyboardInterrupt:
        print("\nStopped. Your meeting note is saved.")
        return
    if spoken:
        try:
            speak_summary(output)
        except KeyboardInterrupt:
            print(f"\nStopped. Resume later with: claude --resume {session_id}")
            return
    print("Reply below to answer questions or request changes. Type quit or exit to finish.")
    while True:
        try:
            reply = input("You: ").strip()
            if reply.lower() in {"quit", "exit", "/quit", "/exit"}:
                break
            if not reply:
                continue
            try:
                output = run_claude(note, auto=False, session_id=session_id, reply=reply)
            except RuntimeError as err:
                print(f"{err}\nNo automatic retry. You can enter another reply or quit.", file=sys.stderr)
                continue
            if spoken:
                speak_summary(output)
        except (EOFError, KeyboardInterrupt):
            print()
            break
    print(f"Conversation ended. Resume later with: claude --resume {session_id}")


def speak(text: str) -> None:
    """Read aloud with Piper, including from terminals opened before setup."""
    piper = shutil.which("piper")
    command = [piper] if piper else []
    if not command and importlib.util.find_spec("piper_tts") is not None:
        command = [sys.executable, "-m", "piper_tts"]
    model = os.environ.get("PIPER_MODEL")
    if not model and sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                model, _ = winreg.QueryValueEx(key, "PIPER_MODEL")
                model = os.path.expandvars(model)
        except OSError:
            pass
    if not command or not model:
        print("Skipping read-back: install Piper and set PIPER_MODEL to a voice .onnx file.")
        return
    out = Path(tempfile.gettempdir()) / "standup-summary.wav"
    subprocess.run(command + ["--model", model, "--output_file", str(out)], input=text, text=True, check=True)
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
    p.add_argument("--plan-first", action="store_true", help="show Claude's plan, then accept terminal replies in the same session")
    p.add_argument("--speak", action="store_true", help="read Claude's summary back with Piper")
    args = p.parse_args()

    if args.no_claude:
        execute(args)
        return
    try:
        demo_state.begin(REPO)
    except (RuntimeError, OSError, ValueError) as err:
        sys.exit(f"Could not save the pre-demo baseline: {err}")
    try:
        execute(args)
    finally:
        try:
            demo_state.finish(REPO)
        except (RuntimeError, OSError, ValueError) as err:
            print(f"Could not checkpoint demo changes for reset: {err}", file=sys.stderr)


def execute(args: argparse.Namespace) -> None:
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
    if args.plan_first:
        run_plan_conversation(note, spoken=args.speak)
        return
    try:
        output = run_claude(note, auto=True)
    except RuntimeError as err:
        sys.exit(str(err))
    if args.speak:
        speak_summary(output)


if __name__ == "__main__":
    main()
