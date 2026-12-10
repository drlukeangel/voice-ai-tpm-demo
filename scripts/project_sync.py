"""Add approved FieldVoice issues to the existing release roadmap."""
import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

REPO = "drlukeangel/voice-ai-tpm-demo"
PROJECT = "PVT_kwHOAVZOMc4BvWL0"
OWNER = "drlukeangel"
NEXT_RELEASE = "v0.2 - Demo readiness"


def gh(*args):
    result = subprocess.run(["gh", *args], cwd=Path(__file__).resolve().parent.parent,
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout) if result.stdout.strip() else {}


def sync(number: int, meeting_date: str | None, new: bool) -> None:
    if meeting_date:
        dt.date.fromisoformat(meeting_date)
    if new and not meeting_date:
        raise ValueError("New demo issues require --meeting-date for their planned start.")
    issue = gh("issue", "view", str(number), "--repo", REPO, "--json", "body,state,url")
    fields = {f["name"]: f for f in gh("project", "field-list", "6", "--owner", OWNER, "--format", "json")["fields"]}
    if "Release" not in fields:
        fields["Release"] = gh("project", "field-create", "6", "--owner", OWNER,
                               "--name", "Release", "--data-type", "SINGLE_SELECT",
                               "--single-select-options", "v0.1 - Pilot foundation," + NEXT_RELEASE,
                               "--format", "json")
    item = gh("project", "item-add", "6", "--owner", OWNER, "--url", issue["url"], "--format", "json")

    def set_field(name, flag, value):
        gh("project", "item-edit", "--id", item["id"], "--project-id", PROJECT,
           "--field-id", fields[name]["id"], flag, value)

    def select(name, value):
        options = {option["name"]: option["id"] for option in fields[name]["options"]}
        if value not in options:
            raise ValueError(f"Project field {name!r} has no option {value!r}.")
        set_field(name, "--single-select-option-id", options[value])

    select("Status", "Done" if issue["state"] == "CLOSED" else "Todo")
    if new:
        select("Release", NEXT_RELEASE)
        set_field("Start date", "--date", meeting_date)
        due = re.search(r"\*\*Due:\*\*\s*(\d{4}-\d{2}-\d{2})", issue["body"])
        if due:
            target = dt.date.fromisoformat(due.group(1))
            if target < dt.date.fromisoformat(meeting_date):
                raise ValueError("Due date precedes the meeting; review dates before scheduling the roadmap.")
            set_field("Target date", "--date", target.isoformat())
        else:
            print(f"Issue #{number}: no explicit due date; Target date left unset.")
    print(f"Synced issue #{number}: https://github.com/users/{OWNER}/projects/6/views/1")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--meeting-date")
    parser.add_argument("--new", action="store_true", help="assign next release and planned dates for a newly created demo issue")
    args = parser.parse_args()
    try:
        sync(args.issue, args.meeting_date, args.new)
    except (RuntimeError, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Project sync failed: {error}\nIssue still exists; do not recreate it.\n")
