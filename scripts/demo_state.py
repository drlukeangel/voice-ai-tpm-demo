"""Save a pre-demo baseline and restore it without rewriting Git history.

Walkthrough: begin() captures file contents + issues/comments + roadmap fields;
finish() records the state left by the demo; reset() compares live state against
both snapshots before restoring the baseline with a new commit and normal push.

This is a checkpoint-based rehearsal tool, not a general GitHub backup service.
Changes made between begin and finish are considered part of the demo window.
API operations are not atomic: the checkpoint is retained on failure so a reset
can be reviewed and retried. Issue numbers and audit history cannot be rewound.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

PROJECT_ID = "PVT_kwHOAVZOMc4BvWL0"
PROJECT_FIELDS = {"Status", "Release", "Start date", "Target date"}


def run(root: Path, *command: str, data=None, env=None) -> str:
    result = subprocess.run(command, cwd=root, input=data, env=env,
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{' '.join(command)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def snapshot_path(root: Path) -> Path:
    # Keep operational state in Git's private directory, outside committed demo
    # content. --git-path also resolves the correct location for a worktree.
    return (root / run(root, "git", "rev-parse", "--git-path", "fieldvoice-demo.json")).resolve()


def tree(root: Path) -> str:
    """Snapshot non-ignored file contents without changing the user's index."""
    if run(root, "git", "ls-files", "-u"):
        raise RuntimeError("Resolve Git conflicts before starting or resetting the demo.")
    with tempfile.TemporaryDirectory(prefix="fieldvoice-index-") as directory:
        # A separate index lets git add -A capture tracked AND new non-ignored
        # files without disturbing the user's staging area. A tree records file
        # contents, not staged-vs-unstaged intent; reset restores those contents.
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(directory) / "index"))
        run(root, "git", "read-tree", "HEAD", env=env)
        run(root, "git", "add", "-A", env=env)
        return run(root, "git", "write-tree", env=env)


def api(root: Path, endpoint: str, *, method="GET", payload=None):
    command = ["gh", "api", endpoint, "--method", method]
    if payload is not None:
        command += ["--input", "-"]
    output = run(root, *command, data=json.dumps(payload) if payload is not None else None)
    return json.loads(output) if output else None


def pages(root: Path, endpoint: str):
    return [item for page in json.loads(run(root, "gh", "api", endpoint, "--paginate", "--slurp")) for item in page]


def graphql(root: Path, query: str, variables: dict):
    result = api(root, "graphql", method="POST", payload={"query": query, "variables": variables})
    if result.get("errors"):
        raise RuntimeError(f"GitHub Project API failed: {result['errors']}")
    return result["data"]


def project_items(root: Path, repo: str) -> dict:
    """Capture only this repository's issues and the four demo roadmap fields."""
    query = """query($project: ID!, $cursor: String) {
      node(id: $project) { ... on ProjectV2 { items(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { id content { ... on Issue { id number repository { nameWithOwner } } }
          fieldValues(first: 100) { nodes {
            ... on ProjectV2ItemFieldSingleSelectValue { optionId field { ... on ProjectV2SingleSelectField { id name } } }
            ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2Field { id name } } }
          } }
        }
      } } }
    }"""
    result, cursor = {}, None
    while True:
        data = graphql(root, query, {"project": PROJECT_ID, "cursor": cursor})
        if not data.get("node"):
            raise RuntimeError("Cannot read FieldVoice Project 6; check GitHub project permissions.")
        connection = data["node"]["items"]
        for item in connection["nodes"]:
            content = item.get("content") or {}
            if content.get("repository", {}).get("nameWithOwner") != repo:
                continue
            fields = {}
            for value in item["fieldValues"]["nodes"]:
                field = value.get("field", {})
                if field.get("name") in PROJECT_FIELDS:
                    fields[field["id"]] = ({"singleSelectOptionId": value["optionId"]}
                                           if "optionId" in value else {"date": value["date"]})
            result[str(content["number"])] = {"id": item["id"], "content_id": content["id"], "fields": fields}
        if not connection["pageInfo"]["hasNextPage"]:
            return result
        cursor = connection["pageInfo"]["endCursor"]


def project_mutation(root: Path, operation: str, inputs: dict):
    typename = operation[0].upper() + operation[1:] + "Input"
    graphql(root, f"mutation($input: {typename}!) {{ result: {operation}(input: $input) {{ clientMutationId }} }}",
            {"input": {"projectId": PROJECT_ID, **inputs}})


def restore_project(root: Path, before: dict, current: dict):
    for number in set(before) | set(current):
        old, now = before.get(number), current.get(number)
        if old == now:
            continue
        if old is None:
            project_mutation(root, "deleteProjectV2Item", {"itemId": now["id"]})
            continue
        # Membership deletions cannot preserve the original item's identity.
        if now is None:
            raise RuntimeError(f"Project item for issue #{number} was removed; restore its membership before reset.")
        for field in set(old["fields"]) | set(now["fields"]):
            value = old["fields"].get(field)
            if value == now["fields"].get(field):
                continue
            inputs = {"itemId": now["id"], "fieldId": field}
            if value is None:
                project_mutation(root, "clearProjectV2ItemFieldValue", inputs)
            else:
                project_mutation(root, "updateProjectV2ItemFieldValue", {**inputs, "value": value})


def issues(root: Path, repo: str) -> dict:
    # GitHub's REST issues endpoint also returns pull requests. Exclude them:
    # this demo must never interpret a PR as an issue to restore or delete.
    result = {}
    for issue in pages(root, f"repos/{repo}/issues?state=all&per_page=100"):
        if "pull_request" in issue:
            continue
        number = str(issue["number"])
        result[number] = {
            "title": issue["title"], "body": issue["body"] or "", "state": issue["state"],
            "labels": sorted(label["name"] for label in issue["labels"]),
            "milestone": issue["milestone"]["number"] if issue.get("milestone") else None,
            "assignees": sorted(user["login"] for user in issue.get("assignees", [])),
            "comments": {str(c["id"]): c["body"] or "" for c in
                         pages(root, f"repos/{repo}/issues/{number}/comments?per_page=100")},
        }
    return result


def save(path: Path, state: dict) -> None:
    # Replace the complete JSON only after writing it, avoiding a half-written
    # checkpoint if saving fails. This does not make remote API changes atomic.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)


def begin(root: Path) -> None:
    path = snapshot_path(root)
    branch = run(root, "git", "branch", "--show-current")
    if not branch:
        raise RuntimeError("Start the demo on a branch, not detached HEAD.")
    if path.exists():
        # Keep the ORIGINAL baseline across retries and additional demo turns.
        # Taking a new baseline here would make the demo changes permanent from
        # reset's point of view. A successful reset clears it for the next run.
        state = json.loads(path.read_text(encoding="utf-8"))
        if state["branch"] != branch:
            raise RuntimeError(f"Existing demo baseline belongs to {state['branch']}; return to that branch.")
        print(f"Keeping pre-demo baseline: {path}")
        return
    repo = run(root, "gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    baseline_tree = tree(root)
    baseline_issues = issues(root, repo)
    baseline_project = project_items(root, repo)
    state = {"branch": branch, "repo": repo, "before_tree": baseline_tree,
             "before_issues": baseline_issues, "after_tree": baseline_tree,
             "after_issues": baseline_issues, "before_project": baseline_project,
             "after_project": baseline_project}
    # Keep the baseline objects reachable even after Git garbage collection.
    run(root, "git", "update-ref", "refs/fieldvoice/demo-baseline", baseline_tree)
    save(path, state)
    print(f"Saved pre-demo files and issue state: {path}")


def finish(root: Path) -> None:
    # Checkpoint what actually exists, including partial or plan-only results.
    # Reset can then distinguish recorded demo changes from subsequent edits.
    path = snapshot_path(root)
    state = json.loads(path.read_text(encoding="utf-8"))
    if state["branch"] != run(root, "git", "branch", "--show-current"):
        raise RuntimeError("Branch changed during the demo; baseline retained, reset requires review.")
    state["after_tree"] = tree(root)
    state["after_issues"] = issues(root, state["repo"])
    state["after_project"] = project_items(root, state["repo"])
    save(path, state)


def matches_reset_progress(current, before, after) -> bool:
    """A retry may contain a mixture of already-restored and untouched fields."""
    # After a failed reset, one field may already be restored while another is
    # still at its demo value. Accept only those two known values recursively;
    # a third value signals new work that needs review rather than overwriting.
    if current == before or current == after:
        return True
    if all(isinstance(value, dict) for value in (current, before, after)):
        return all(matches_reset_progress(current.get(key), before.get(key), after.get(key))
                   for key in set(current) | set(before) | set(after))
    return False


def reset(root: Path, dry_run=False) -> None:
    # Phase 1: read and validate everything we can before making changes. The
    # comparison is content-based, so an unrelated later edit blocks reset.
    path = snapshot_path(root)
    if not path.exists():
        raise RuntimeError("No saved pre-demo baseline. Nothing was reset.")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state["branch"] != run(root, "git", "branch", "--show-current"):
        raise RuntimeError(f"Return to branch {state['branch']} before resetting.")
    # Detect work done after the recorded demo rather than discarding it.
    if tree(root) not in {state["after_tree"], state["before_tree"]}:
        raise RuntimeError("Files changed after the demo checkpoint. Preserve/review that work before reset.")
    current = issues(root, state["repo"])
    before, after = state["before_issues"], state["after_issues"]
    project = project_items(root, state["repo"]) if "before_project" in state else None
    if project is not None:
        project_before, project_after = state["before_project"], state["after_project"]
        project_changed = {n for n in set(project_before) | set(project_after)
                           if project_before.get(n) != project_after.get(n)}
        for number in project_changed:
            if not (matches_reset_progress(project.get(number), project_before.get(number), project_after.get(number))
                    if state.get("reset_started") else
                    project.get(number) in (project_before.get(number), project_after.get(number))):
                raise RuntimeError(f"Project item for issue #{number} changed after the demo; nothing reset.")
            if number in project_before and number not in project:
                raise RuntimeError(f"Project item for issue #{number} was removed; restore its membership before reset.")
    changed = [n for n in set(before) | set(after) if before.get(n) != after.get(n)]
    # Only issues changed during the checkpoint window are reset. Issues added
    # later are outside this set; modifications to demo-touched issues are
    # checked below so later collaboration is not silently discarded.
    for number in changed:
        if not (matches_reset_progress(current.get(number), before.get(number), after.get(number))
                if state.get("reset_started") else current.get(number) in (before.get(number), after.get(number))):
            raise RuntimeError(f"Issue #{number} changed after the demo; nothing reset. Review it first.")
        if number in before and number not in current:
            raise RuntimeError(f"Original issue #{number} was deleted; GitHub cannot restore its number.")
        if number in before and any(c not in current[number]["comments"] for c in before[number]["comments"]):
            raise RuntimeError(f"Original comments on #{number} were deleted; cannot restore their identities.")
    print(f"Restore pre-demo files on {state['branch']}; restore/delete demo issues: {', '.join(sorted(changed)) or 'none'}")
    if dry_run:
        print("Preview only. No files, issues, commits, or remote branches changed.")
        return
    # Validate a destination before changing local files or GitHub issues.
    run(root, "git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    state["reset_started"] = True
    # Phase 2: persist retry intent BEFORE the first remote mutation. Failures
    # retain this file; a later attempt can recognize partially restored state.
    save(path, state)
    if project is not None:
        # Remove demo items explicitly, before deleting their issues, avoiding orphan cards.
        restore_project(root, {n: project_before[n] for n in project_changed if n in project_before},
                        {n: project[n] for n in project_changed if n in project})
    for number in changed:
        old = before.get(number)
        now = current.get(number)
        if old is None:
            # Missing from the baseline but present after the demo means newly
            # created demo issue: delete it, rather than merely closing it.
            if now is not None:
                run(root, "gh", "issue", "delete", number, "--repo", state["repo"], "--yes")
            continue
        if now == old:
            continue
        endpoint = f"repos/{state['repo']}/issues/{number}"
        api(root, endpoint, method="PATCH", payload={k: old[k] for k in
            ("title", "body", "state", "labels", "milestone", "assignees") if k in old})
        for comment, body in now["comments"].items():
            # Preserve original comment IDs; remove demo-added comments and
            # restore edits to old bodies. Timeline events remain on GitHub.
            comment_endpoint = f"repos/{state['repo']}/issues/comments/{comment}"
            if comment not in old["comments"]:
                api(root, comment_endpoint, method="DELETE")
            elif body != old["comments"][comment]:
                api(root, comment_endpoint, method="PATCH", payload={"body": old["comments"][comment]})
    # Also remove new non-ignored files from an uncommitted plan-only run.
    added = run(root, "git", "diff", "--name-only", "--diff-filter=A", "-z",
                state["before_tree"], state["after_tree"]).split("\0")
    for name in filter(None, added):
        target = root / name
        if not target.resolve().is_relative_to(root.resolve()):
            raise RuntimeError(f"Refusing to remove a path outside the repository: {name}")
        if target.is_file() or target.is_symlink():
            target.unlink()
    # Phase 3: restore file CONTENTS, then publish an ordinary restoration commit.
    # This preserves Git history and pre-demo uncommitted content captured by
    # tree(). Ignored audio/model files were never part of that tree.
    run(root, "git", "restore", "--source", state["before_tree"], "--staged", "--worktree", "--", ".")
    if run(root, "git", "diff", "--cached", "--name-only"):
        run(root, "git", "commit", "-m", "Restore FieldVoice pre-demo baseline")
    run(root, "git", "push")
    # Only discard recovery information after the push succeeds. A rejected
    # push leaves the baseline available; there is deliberately no force push.
    path.unlink()
    run(root, "git", "update-ref", "-d", "refs/fieldvoice/demo-baseline")
    print("Pre-demo files and issue contents restored; normal Git push succeeded. Issue numbers and history are not reset.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["begin", "finish", "reset"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    try:
        if args.action == "reset":
            reset(root, args.dry_run)
        else:
            {"begin": begin, "finish": finish}[args.action](root)
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\nBaseline retained if present; reset may be partially applied. No force push was attempted.\n")
