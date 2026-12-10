import unittest
from unittest.mock import patch
from scripts import project_sync


class ProjectSyncTests(unittest.TestCase):
    def exercise(self, body, state="OPEN", new=True):
        fields = {"fields": [
            {"name": "Release", "id": "release", "options": [
                {"name": "v0.1 - Pilot foundation", "id": "r1"},
                {"name": "v0.2 - Demo readiness", "id": "r2"}]},
            {"name": "Status", "id": "status", "options": [
                {"name": "Todo", "id": "todo"}, {"name": "Done", "id": "done"}]},
            {"name": "Start date", "id": "start"}, {"name": "Target date", "id": "target"},
        ]}
        def fake(*args):
            if args[:2] == ("issue", "view"):
                return {"body": body, "state": state, "url": "https://github.com/drlukeangel/voice-ai-tpm-demo/issues/21"}
            if args[:2] == ("project", "field-list"):
                return fields
            if args[:2] == ("project", "item-add"):
                return {"id": "item"}
            return {}
        with patch.object(project_sync, "gh", side_effect=fake) as gh:
            project_sync.sync(21, "2026-12-10", new)
        return [call.args for call in gh.call_args_list if call.args[:2] == ("project", "item-edit")]

    def test_new_issue_sets_actual_project_dates_and_next_release(self):
        calls = self.exercise("**Due:** 2026-12-21")
        values = {c[c.index("--field-id") + 1]: c[-1] for c in calls}
        self.assertEqual(values, {"release": "r2", "status": "todo", "start": "2026-12-10", "target": "2026-12-21"})

    def test_undated_new_issue_has_no_invented_target(self):
        calls = self.exercise("No due date agreed.")
        self.assertFalse(any("target" in c for c in calls))

    def test_closure_updates_status_without_reclassifying_existing_issue(self):
        calls = self.exercise("", "CLOSED", False)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][-1], "done")


if __name__ == "__main__":
    unittest.main()
