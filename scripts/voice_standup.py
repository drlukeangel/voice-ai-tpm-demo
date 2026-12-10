"""Voice standup -> meeting note -> GitHub issues.

Demo walkthrough: microphone/file -> local Whisper -> Markdown note -> Claude
plan and approval -> GitHub updates -> optional local Piper spoken summary.
Audio transcription and speech synthesis run locally; Claude and GitHub use
remote services. The meeting-to-issues skill supplies the workflow policy,
while this script handles audio, files, subprocesses, and terminal replies.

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
# Mono 16 kHz is sufficient for speech recognition and keeps recordings small.


def record_until_enter() -> Path:
    """Capture one spoken standup and return the saved WAV's path.

    Inputs: no arguments; uses the operating system's default microphone and
    waits for Enter on stdin. Audio is mono, 16 kHz, collected in memory while
    the user speaks. The sounddevice callback supplies successive audio chunks.

    Output/side effects: writes a timestamped WAV in the system temporary
    directory, prints its location/duration, and returns a Path for transcribe().
    If no chunks arrived, writes one silent sample instead of concatenating an
    empty list. Device, input, and file errors propagate to the caller.

    Demo talking point: recording and transcription are separate stages, so a
    saved recording can be reused with --audio without recording another take.
    """
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    chunks: list = []

    def callback(indata, frames, time, status):  # noqa: ARG001
        """Copy one audio buffer into this recording's in-memory chunk list.

        sounddevice invokes this on its audio thread. indata contains sample
        values; frames, time, and status are callback metadata required by the
        library's signature but unused here. Return nothing and keep work small:
        no transcription, disk writes, or terminal interaction on this thread.
        """
        # PortAudio reuses its input buffer. Copy each chunk before returning
        # so later callbacks cannot overwrite audio we have already collected.
        chunks.append(indata.copy())

    print("Recording. Talk through the standup, then press Enter to stop.")
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=callback):
        # Audio arrives on the callback thread while the terminal waits here.
        # Leaving the context closes the stream before we assemble the WAV.
        input()
    audio = np.concatenate(chunks, axis=0) if chunks else np.zeros((1, 1), dtype="float32")
    out = Path(tempfile.gettempdir()) / f"standup-{dt.datetime.now():%Y%m%d-%H%M%S}.wav"
    sf.write(out, audio, SAMPLE_RATE)
    print(f"Saved audio to {out} ({len(audio) / SAMPLE_RATE:.0f} s)")
    return out


def add_cuda_dlls() -> None:
    """Make pip-installed NVIDIA libraries discoverable in this process.

    Inputs/output: no arguments and no return value. On Windows, searches the
    installed nvidia namespace for cuBLAS and cuDNN bin/lib directories, then
    registers existing directories and prepends them to this process's PATH.
    Other operating systems, or a missing nvidia package, are a no-op.

    This prepares library lookup before Whisper initializes its GPU backend;
    it does not install drivers, download CUDA, or prove the GPU is usable.
    It changes process configuration only, not the persistent Windows PATH.
    """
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
    """Turn an existing audio file into English text using local Whisper.

    Args:
        audio: Path to the recording or a file supplied through --audio.
        model_name: faster-whisper model name/path, such as large-v3. Named
            models may download weights on first use; inference runs locally.

    Returns:
        Nonempty segment text joined with newlines, without timestamps. May
        return an empty string when no speech is recognized; execute() checks it.

    Attempts CUDA float16, then CUDA int8, then CPU int8. Each attempt constructs
    a model with that configuration. GPU-attempt exceptions trigger fallback;
    a final CPU failure propagates rather than claiming transcription succeeded.
    Voice activity detection (VAD) filters non-speech portions before recognition.
    """
    add_cuda_dlls()
    from faster_whisper import WhisperModel

    def run(device: str, compute_type: str) -> str:
        """Perform one complete inference attempt with a specific backend.

        device selects cuda or cpu; compute_type selects numerical precision.
        The enclosing function supplies audio and model_name. Consume all lazy
        segments and return cleaned text so decoding/inference errors are raised
        inside this attempt and handled by transcribe()'s fallback policy.
        """
        model = WhisperModel(model_name, device=device, compute_type=compute_type)
        segments, _info = model.transcribe(str(audio), language="en", vad_filter=True)
        # Segments are lazy: consuming them performs the actual inference.
        # Keep consumption inside run() so failures reach the fallback handler.
        return "\n".join(seg.text.strip() for seg in segments if seg.text.strip())

    print(f"Transcribing with Whisper '{model_name}' on the GPU...")
    last_err: Exception | None = None
    # Try GPU half precision, then GPU integer quantization, then CPU int8.
    # This improves hardware compatibility; it cannot repair a decoder/package
    # incompatibility shared by all devices (for example an incompatible PyAV).
    for compute_type in ("float16", "int8"):
        try:
            return run("cuda", compute_type)
        except Exception as err:  # no CUDA, unsupported float16, missing cuDNN, OOM, etc.
            last_err = err
    print(f"GPU failed ({last_err.__class__.__name__}: {last_err}). Falling back to CPU, this is slower.")
    return run("cpu", "int8")


def write_note(transcript: str, title: str, date: dt.date) -> Path:
    """Persist the transcript as a new, unprocessed Markdown meeting note.

    Args:
        transcript: Recognized speech or text supplied with --text.
        title: Human-readable meeting title, also used to build the filename.
        date: Meeting date used in the filename, heading, and front matter.

    Returns the path written under docs/meetings. Creates that directory if
    needed and appends -2, -3, etc. when a filename already exists. Nonblank
    transcript lines become Markdown bullets; this does not extract tasks yet.

    Front matter tells the skill this is a standup with processed: false.
    Weekly reports are governed by the skill and the user's explicit request,
    not generated by this function. File-writing errors propagate to the caller.
    """
    # The note is the durable handoff to Claude, not an already-approved action
    # list. The skill later marks it processed only after approved execution.
    MEETINGS.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "standup"
    path = MEETINGS / f"{date.isoformat()}-{slug}.md"
    n = 2
    # Repeated rehearsals on the same date get a suffix; never overwrite a take.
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
    """Run one Claude CLI turn and return its printed text response.

    Args:
        note: Saved meeting note inside REPO, referenced in the initial prompt.
        auto: On the initial turn, True requests execution; False requests a
            plan that waits for explicit approval before workflow mutations.
        session_id: Optional UUID; starts that session on the initial turn and
            resumes it for a reply. The conversation loop always provides one.
        reply: None for the initial prompt, otherwise the user's terminal text.
            Follow-ups rely on saved context rather than repeating the note.

    Runs in the repository so Claude can find the skill and project files.
    Captures and prints stdout after completion, then returns it for read-back.
    The permitted tools support approved issue/file/project changes and Git
    publication; this function can therefore cause remote mutations through
    Claude. Approval policy is expressed in the prompt and skill instructions.

    Missing CLI exits with guidance. Launch failures or nonzero exit codes raise
    RuntimeError. A failed turn is not proof that no changes occurred, so callers
    must not blindly retry it. This function never reads terminal replies itself.
    """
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
    # Initial turns include the source note and approval policy. Follow-ups send
    # the user's actual answer into the saved session rather than rebuilding a
    # plan from scratch or treating entry into this loop as approval.
    prompt = (f"{reply}\n\n{summary_instruction}" if reply is not None else
              f"Use the meeting-to-issues skill on {rel}. {go} {summary_instruction}")
    # These tools enable the approved workflow, including the user's requested
    # whole-repository commit and normal push. Plan-first is enforced by the
    # prompt/skill instructions, NOT by a read-only subprocess sandbox.
    cmd = [
        claude, "-p", prompt,
        # Select Claude Sonnet explicitly on every turn, including --resume.
        # This is independent of args.model, which chooses the local Whisper
        # transcription model. The alias tracks the CLI's current Sonnet model.
        "--model", "sonnet",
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
        # Use our UUID for the first turn and resume that exact conversation on
        # subsequent turns; "continue latest" could pick up an unrelated chat.
        cmd += ["--resume" if reply is not None else "--session-id", session_id]
    print("Running Claude Code with the meeting-to-issues skill...\n")
    try:
        # Python owns terminal input. Claude receives its prompt as an argument
        # and must not compete for stdin. Output is displayed after each turn.
        result = subprocess.run(cmd, cwd=REPO, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8")
    except OSError as err:
        raise RuntimeError(f"Could not start Claude: {err}") from err
    print(result.stdout)
    if result.returncode != 0:
        raise RuntimeError(f"Claude failed (exit {result.returncode}): {result.stderr.strip()}")
    return result.stdout


def speak_summary(output: str) -> None:
    """Extract a short spoken response from Claude's full terminal output.

    Takes the text after the first SUMMARY: marker, or the last 600 characters
    if the marker is absent. Empty text is skipped. Delegates local synthesis
    and playback to speak(); it does not generate or rewrite the summary.

    Returns nothing. Reports OS/subprocess read-back failures without losing
    the displayed text or stopping the conversation. KeyboardInterrupt is left
    for the conversation loop to handle as an explicit user interruption.
    """
    # Read the concise requested summary, rather than narrating the whole plan.
    # A bounded fallback still provides read-back if Claude omits the marker.
    summary = output.split("SUMMARY:", 1)[-1].strip() if "SUMMARY:" in output else output[-600:]
    if summary:
        try:
            speak(summary)
        except (OSError, subprocess.CalledProcessError) as err:
            print(f"Read-back failed: {err}. The text response is still available above.", file=sys.stderr)


def run_claude_conversation(note: Path, spoken: bool, *, auto: bool = False) -> None:
    """Keep the initial request and terminal follow-ups in one Claude session.

    Args:
        note: Existing transcript note to discuss and optionally act upon.
        spoken: Whether to read each successful turn's summary aloud locally.
        auto: True requests execution immediately; False starts with a plan that
            requires approval. Both modes offer follow-up replies after a turn.

    Creates one UUID, sends the initial request, then waits at You: for actual
    user text. Each nonblank reply resumes that exact session, retaining the
    plan, questions, and approval context. Entering the loop or pressing an
    empty Enter does not approve anything. The user's reply can approve work,
    ask a question, or revise the plan.

    Returns after quit/exit (including slash forms), EOF, or interruption.
    An initial Claude failure exits; a later failure is printed and leaves the
    prompt available without automatic replay. Prints a CLI resume command on
    normal exit so the persisted conversation can be reopened later.
    """
    session_id = str(uuid.uuid4())
    print(f"Claude session: {session_id}")
    try:
        output = run_claude(note, auto=auto, session_id=session_id)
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
    print("\nClaude's response is complete. Enter a follow-up message below, or type quit to finish.")
    while True:
        try:
            reply = input("You (follow-up, or quit/exit to finish): ").strip()
            if reply.lower() in {"quit", "exit", "/quit", "/exit"}:
                break
            if not reply:
                continue
            try:
                output = run_claude(note, auto=False, session_id=session_id, reply=reply)
            except RuntimeError as err:
                # A failed turn may already have made some remote changes.
                # Do not automatically replay it and risk duplicate actions.
                print(f"{err}\nNo automatic retry. You can enter another reply or quit.", file=sys.stderr)
                continue
            if spoken:
                speak_summary(output)
        except (EOFError, KeyboardInterrupt):
            print()
            break
    print(f"Conversation ended. Resume later with: claude --resume {session_id}")


def speak(text: str) -> None:
    """Synthesize text with the selected local Piper voice and play the WAV.

    Input: plain summary text. Finds the piper executable, falling back to the
    piper_tts module in this Python installation. Resolves the ONNX model from
    process PIPER_MODEL first, then the persistent Windows user setting when
    absent. This permits existing terminals to discover a newly installed voice
    without a PATH refresh; an explicit terminal override still takes priority.

    Returns nothing. Writes standup-summary.wav in the temporary directory and
    plays it with winsound on Windows, or aplay/afplay when available elsewhere.
    Windows playback blocks until done. Missing configuration prints a skip
    message; synthesis/Windows playback errors propagate to speak_summary().
    On other systems an absent player leaves the WAV synthesized but unplayed,
    and an external player's nonzero exit status is not raised here.

    This stage uses no cloud TTS API and does not record the microphone. Voice
    selection lives outside the repository, so demo reset does not change it.
    """
    piper = shutil.which("piper")
    command = [piper] if piper else []
    # Use this Python's installed module when an older terminal has not picked
    # up the Scripts directory on PATH. No cloud TTS service is involved.
    if not command and importlib.util.find_spec("piper_tts") is not None:
        command = [sys.executable, "-m", "piper_tts"]
    model = os.environ.get("PIPER_MODEL")
    # An explicit process override wins. Otherwise read the persistent Windows
    # user setting directly: already-open shells do not refresh env vars when
    # a voice is installed or selected. The model stays outside the repository.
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
    # Synthesize a WAV first, then block until playback finishes so the spoken
    # summary completes before the next You: prompt. Only this preview is reused;
    # microphone recordings have separate timestamped filenames.
    subprocess.run(command + ["--model", model, "--output_file", str(out)], input=text, text=True, check=True)
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(out), winsound.SND_FILENAME)
    else:
        player = shutil.which("aplay") or shutil.which("afplay")
        if player:
            subprocess.run([player, str(out)], check=False)


def main() -> None:
    """Parse command-line options and manage the demo checkpoint lifecycle.

    Inputs come from argv: --audio and --text are mutually exclusive, while no
    source flag selects the microphone. Other flags control title/date, Whisper
    model, Claude involvement, interactive planning, and spoken read-back.

    --no-claude calls execute() directly for local note creation. Otherwise,
    capture the pre-demo baseline BEFORE creating the note, then run execute().
    A baseline failure stops the workflow. The finally block checkpoints actual
    results even after errors or early exits, enabling later reset to recognize
    partial changes. Checkpoint failures are reported rather than hidden.

    Returns nothing on success; argument parsing and fatal setup errors may
    exit the process. This function coordinates recovery; it never calls reset.
    """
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
    # Capture the baseline before even writing the transcript note. Reset can
    # then remove this run's note as well as its approved GitHub/file changes.
    try:
        demo_state.begin(REPO)
    except (RuntimeError, OSError, ValueError) as err:
        sys.exit(f"Could not save the pre-demo baseline: {err}")
    try:
        execute(args)
    finally:
        # Record partial progress even when the conversation fails or exits.
        # Reset compares against this checkpoint to detect later unrelated work.
        # This network read happens AFTER the spoken summary. Without a visible
        # message the demo looks stuck, even though saving needs no input.
        print("\nSaving reset checkpoint from GitHub. Please wait; no exit command is needed...", flush=True)
        try:
            demo_state.finish(REPO)
        except KeyboardInterrupt:
            # Ctrl+C must not produce a misleading crash after published work.
            # Saving is atomic, so the previous checkpoint remains available,
            # but it may not include this run's latest changes until refreshed.
            print("\nCheckpoint saving interrupted. Published changes were not rolled back.\n"
                  "Before editing files or resetting, finish saving with:\n"
                  "  python scripts/demo_state.py finish", file=sys.stderr)
            raise SystemExit(130) from None
        except (RuntimeError, OSError, ValueError) as err:
            print(f"Could not checkpoint demo changes for reset: {err}\n"
                  "Published changes were not rolled back. Resolve the error, then run:\n"
                  "  python scripts/demo_state.py finish", file=sys.stderr)
            raise SystemExit(1) from None
        else:
            print("Reset checkpoint saved.", flush=True)
    print("Done. Returning to the terminal.", flush=True)


def execute(args: argparse.Namespace) -> None:
    """Run the selected input-to-note-to-Claude path using parsed CLI options.

    args is the Namespace created by main(). Read --text directly, transcribe
    --audio, or record and transcribe the microphone. Reject an empty transcript
    before writing a note, and print the transcript so the user can inspect it.

    Always save the note first. --no-claude then returns; otherwise enter a
    persistent conversation. --plan-first requests approval before execution;
    the default requests immediate execution. Both modes accept follow-ups or
    quit after the response. --speak reads each successful Claude summary.

    Returns nothing. Input/recording/transcription errors propagate; empty text
    and initial Claude failures exit with a message. Baseline management is
    deliberately left to main(), which wraps this entire sequence in recovery
    bookkeeping rather than mixing checkpoint logic into each stage.
    """
    # All three inputs converge on the same note/Claude path. --text is useful
    # for rehearsals; --audio reuses a recording without opening the microphone.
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
    run_claude_conversation(note, spoken=args.speak, auto=not args.plan_first)


if __name__ == "__main__":
    main()
