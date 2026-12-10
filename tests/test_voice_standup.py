import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import voice_standup as voice


class PlanConversationTests(unittest.TestCase):
    def run_checkpoint_exit(self, failure=None):
        output, errors = io.StringIO(), io.StringIO()

        def finish(_root):
            # The message must be visible BEFORE the potentially slow network read.
            self.assertIn("Saving reset checkpoint", output.getvalue())
            if failure:
                raise failure

        with (
            patch.object(sys, "argv", ["voice_standup.py"]),
            patch.object(voice.demo_state, "begin"),
            patch.object(voice, "execute"),
            patch.object(voice.demo_state, "finish", side_effect=finish) as checkpoint,
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            try:
                voice.main()
                code = 0
            except SystemExit as error:
                code = error.code
        return code, output.getvalue(), errors.getvalue(), checkpoint.call_count

    def test_exit_announces_checkpoint_then_finishes_without_more_input(self):
        with patch("builtins.input", side_effect=AssertionError("No exit prompt needed")):
            code, output, errors, calls = self.run_checkpoint_exit()
        self.assertEqual(code, 0)
        self.assertEqual(calls, 1)
        self.assertIn("Reset checkpoint saved", output)
        self.assertIn("Done. Returning to the terminal", output)
        self.assertEqual(errors, "")

    def test_checkpoint_interrupt_exits_cleanly_with_recovery_command(self):
        code, output, errors, calls = self.run_checkpoint_exit(KeyboardInterrupt())
        self.assertEqual(code, 130)
        self.assertEqual(calls, 1)
        self.assertNotIn("Reset checkpoint saved", output)
        self.assertNotIn("Done. Returning", output)
        self.assertIn("python scripts/demo_state.py finish", errors)
        self.assertIn("not rolled back", errors)

    def test_checkpoint_failure_is_not_reported_as_success(self):
        code, output, errors, calls = self.run_checkpoint_exit(RuntimeError("GitHub unavailable"))
        self.assertEqual(code, 1)
        self.assertEqual(calls, 1)
        self.assertNotIn("Reset checkpoint saved", output)
        self.assertNotIn("Done. Returning", output)
        self.assertIn("GitHub unavailable", errors)

    def run_conversation(self, replies, results=None, spoken=False):
        if results is None:
            results = [subprocess.CompletedProcess([], 0, "Plan\nSUMMARY:\nReady.", "")] * 4
        with (
            patch.object(voice.shutil, "which", return_value="claude"),
            patch.object(voice.subprocess, "run", side_effect=results) as run,
            patch("builtins.input", side_effect=replies),
            patch.object(voice, "speak") as speak,
            contextlib.redirect_stdout(io.StringIO()) as output,
            contextlib.redirect_stderr(io.StringIO()) as errors,
        ):
            voice.run_claude_conversation(voice.REPO / "docs/meetings/example.md", spoken)
        return run.call_args_list, speak.call_args_list, output.getvalue(), errors.getvalue()

    def test_replies_resume_exact_session_and_speak_each_response(self):
        calls, spoken, _, _ = self.run_conversation(
            ["", "Only write the weekly report; do not create issues.", "Explain the risks.", "quit"],
            spoken=True,
        )
        self.assertEqual(len(calls), 3)
        first = calls[0].args[0]
        session = first[first.index("--session-id") + 1]
        self.assertIn("Show me the plan first", first[first.index("-p") + 1])
        for call, reply in zip(calls[1:], ["Only write the weekly report; do not create issues.", "Explain the risks."]):
            command = call.args[0]
            self.assertEqual(command[command.index("--resume") + 1], session)
            self.assertNotIn("--session-id", command)
            self.assertIn(reply, command[command.index("-p") + 1])
            self.assertNotIn("Go ahead and create", command[command.index("-p") + 1])
        self.assertEqual([call.args for call in spoken], [("Ready.",)] * 3)

    def test_eof_interrupt_and_exit_do_not_submit_approval(self):
        for reply in [EOFError(), KeyboardInterrupt(), "exit", "/quit"]:
            with self.subTest(reply=reply):
                calls, spoken, _, _ = self.run_conversation([reply])
                self.assertEqual(len(calls), 1)
                self.assertEqual(spoken, [])

    def test_claude_uses_sonnet_for_initial_and_resumed_turns(self):
        calls, _, _, _ = self.run_conversation(["Explain the plan.", "quit"])
        for call in calls:
            command = call.args[0]
            self.assertIn("--model", command)
            self.assertEqual(command[command.index("--model") + 1], "sonnet")

    def test_failed_reply_is_not_spoken_or_automatically_retried(self):
        results = [
            subprocess.CompletedProcess([], 0, "SUMMARY:\nReady.", ""),
            subprocess.CompletedProcess([], 1, "Partial output", "Connection failed"),
        ]
        calls, spoken, _, errors = self.run_conversation(["Explain the risks.", "quit"], results, True)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(spoken), 1)
        self.assertIn("Connection failed", errors)

    def test_initial_failure_does_not_open_follow_up(self):
        with self.assertRaises(SystemExit):
            self.run_conversation([], [subprocess.CompletedProcess([], 1, "", "Failed")])

    def test_whole_repo_publishing_permissions_and_plan_approval(self):
        calls, _, _, _ = self.run_conversation(["quit"])
        command = calls[0].args[0]
        self.assertIn("Bash(git add -A)", command)
        self.assertIn("Bash(git commit -m:*)", command)
        self.assertIn("Bash(git push)", command)
        self.assertNotIn("Bash(git:*)", command)
        self.assertNotIn("Bash(git push:*)", command)
        self.assertIn("commit or push", command[command.index("-p") + 1])

    def test_cli_both_modes_accept_followups_but_only_plan_mode_waits_for_approval(self):
        for plan in [True, False]:
            with self.subTest(plan=plan), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / "notes.txt"
                source.write_text("Dev will test the headset.", encoding="utf-8")
                argv = ["voice_standup.py", "--text", str(source), "--speak"]
                if plan:
                    argv.append("--plan-first")
                result = subprocess.CompletedProcess([], 0, "SUMMARY:\nReady.", "")
                with (
                    patch.object(voice, "REPO", root),
                    patch.object(voice, "MEETINGS", root / "docs/meetings"),
                    patch.object(voice.demo_state, "begin"),
                    patch.object(voice.demo_state, "finish"),
                    patch.object(sys, "argv", argv),
                    patch.object(voice.shutil, "which", return_value="claude"),
                    patch.object(voice.subprocess, "run", return_value=result) as run,
                    patch("builtins.input", side_effect=["Explain the plan.", "quit"]) as read,
                    patch.object(voice, "speak") as speak,
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    voice.main()
                self.assertEqual(run.call_count, 2)
                self.assertEqual(speak.call_count, 2)
                self.assertEqual(read.call_count, 2)
                command = run.call_args_list[0].args[0]
                prompt = command[command.index("-p") + 1]
                self.assertIn("Show me the plan first" if plan else "Go ahead and create", prompt)
                session = command[command.index("--session-id") + 1]
                resumed = run.call_args_list[1].args[0]
                self.assertEqual(resumed[resumed.index("--resume") + 1], session)
                self.assertEqual(len(list((root / "docs/meetings").glob("*.md"))), 1)

    def test_piper_failure_does_not_end_conversation(self):
        with (
            patch.object(voice.shutil, "which", return_value="claude"),
            patch.object(voice.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "SUMMARY:\nReady.", "")),
            patch("builtins.input", side_effect=["quit"]) as read,
            patch.object(voice, "speak", side_effect=OSError("Audio unavailable")),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as errors,
        ):
            voice.run_claude_conversation(voice.REPO / "docs/meetings/example.md", True)
        self.assertEqual(read.call_count, 1)
        self.assertIn("Read-back failed", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
