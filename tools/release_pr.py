"""Open or refresh the same-repository develop -> main PR. Never merge it."""
import json
import os
import re
import subprocess

import release


START = "<!-- caretaker-kit:release-preview -->"
END = "<!-- /caretaker-kit:release-preview -->"
PREFIX = "chore(release): prepare "


def api(path, method="GET", **fields):
    args = ["gh", "api", "--method", method, "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path]
    payload = None
    if fields:
        args += ["--input", "-"]
        payload = json.dumps(fields)
    return json.loads(subprocess.check_output(args, input=payload, encoding="utf-8"))


def preview(base, head):
    common = release.run("git", "merge-base", base, head)
    tree = release.run("git", "rev-parse", head + "^{tree}")
    if common == head or any(tree == release.run("git", "rev-parse", ref + "^{tree}")
                             for ref in {base, common}):
        return None
    summary = None
    status = "Sync main into develop to recalculate the release versions."
    if common == base:
        try:
            summary = release.plan()
            status = "The current changes do not trigger a version bump."
        except ValueError:
            # CI checks the real plan and reports the reason. Keep the PR visible.
            status = "The release plan is invalid. Check the CI run before merging."
    title = PREFIX + "changes from develop"
    lines = ["## Release preview", ""]
    if summary:
        host, sdk = summary["host"], summary["sdk"]
        title = PREFIX + f"Caretaker Kit {host}"
        if summary["sdk_changed"]:
            title += f" and SDK {sdk}"
        lines += [f"**Caretaker Kit {host}** · **SDK {sdk}**", ""]
        for label, key in (("Caretaker Kit", "host_notes"), ("SDK", "sdk_notes")):
            if summary[key] and (key == "host_notes" or summary["sdk_changed"]):
                lines += ["### " + label, "", *summary[key], ""]
        lines += ["### Game compatibility", "", *release.game_compatibility_notes(release.manifest(), host), ""]
    else:
        lines += [status, ""]
        lines += ["- " + message.splitlines()[0] for message in release.commits(base)]
        lines += [""]
    subjects = release.run("git", "log", "--reverse", "--first-parent", "--format=%s", base + ".." + head)
    numbers = re.findall(r"^Merge pull request #(\d+) from ", subjects, re.M)
    if numbers:
        lines += ["Included pull requests · " + " · ".join("#" + n for n in numbers), ""]
    lines += ["Use **Create a merge commit** when the release is ready. "
              "Merging into main starts the release workflow."]
    # Commit messages must not terminate the managed section or ping users.
    text = "\n".join(lines).replace("<", "&lt;").replace("@", "@\u200b")
    if len(text) > 50000:
        text = text[:50000] + "\n\nSee the Commits tab for the full list."
    return title, START + "\n" + text + "\n" + END


def update(pr, title, block):
    body = pr.get("body") or ""
    if START not in body and END not in body:
        edited = body + ("\n\n" if body else "") + block
    else:
        if body.count(START) != 1 or body.count(END) != 1 or body.index(START) > body.index(END):
            raise ValueError("Repair the release preview markers before updating this PR.")
        edited = body[:body.index(START)] + block + body[body.index(END) + len(END):]
    fields = {}
    if body != edited:
        fields["body"] = edited
    if (pr["user"]["login"] == "github-actions[bot]" and pr["title"].startswith(PREFIX)
            and pr["title"] != title):
        fields["title"] = title
    if fields:
        api(f"pulls/{pr['number']}", "PATCH", **fields)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    owner = repo.split("/")[0]
    head = release.run("git", "rev-parse", "HEAD")
    base = release.run("git", "rev-parse", "refs/remotes/origin/main")
    content = preview(base, head)
    if not content:
        print("No pending changes from develop.")
        return
    title, block = content
    pulls = api(f"pulls?state=open&base=main&head={owner}:develop")
    current = next((p for p in pulls if (p["head"]["repo"] or {}).get("full_name") == repo), None)
    if api("git/ref/heads/develop")["object"]["sha"] != head:
        print("A newer develop run owns this preview.")
        return
    if api("git/ref/heads/main")["object"]["sha"] != base:
        raise SystemExit("main moved during the preview. Rerun against the current branches.")
    if current:
        update(current, title, block)
    else:
        current = api("pulls", "POST", head="develop", base="main", title=title, body=block)
    print("Release PR " + current["html_url"])


if __name__ == "__main__":
    main()
