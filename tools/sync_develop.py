"""Prepare or publish a develop update in a fresh, full-history Actions checkout."""
import argparse
import os
import subprocess


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def merged_commit(branch, main, develop):
    # Compute the merge without checking out develop in the write-enabled job.
    merge = subprocess.run(
        ["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", develop, main],
        stdout=subprocess.PIPE, encoding="utf-8",
    )
    if merge.returncode == 1:
        conflicts = ", ".join(merge.stdout.splitlines()[1:])
        raise SystemExit(f"::error::Resolve the {branch} into develop merge conflicts in a PR. Files: {conflicts}")
    merge.check_returncode()
    return git(
        "-c", "user.name=github-actions[bot]",
        "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit-tree", merge.stdout.strip(), "-p", develop, "-p", main,
        "-m", f"Merge {branch} into develop",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", metavar="CHECKED_CANDIDATE")
    args = parser.parse_args()
    branch = os.environ["RELEASE_BRANCH"]
    if branch == "develop":
        raise SystemExit("The release branch and develop must be distinct.")

    source = git("rev-parse", "HEAD")
    if source != git("rev-parse", f"refs/remotes/origin/{branch}"):
        print(f"A newer {branch} run owns synchronization.")
        return
    develop = git("branch", "--remotes", "--list", "origin/develop", "--format=%(objectname)")
    target = source
    if develop:
        base = git("merge-base", develop, source)
        if base == source:
            print(f"develop already contains {branch} at {source}.")
            return
        if base != develop:
            target = merged_commit(branch, source, develop)

    # Commit timestamps can differ between jobs. Verify both parents and the
    # exact file tree, then use a normal push to reject concurrent changes.
    tree = git("rev-parse", f"{target}^{{tree}}")
    candidate = f"{source}:{develop}:{tree}"
    if args.publish is not None:
        if candidate != args.publish:
            raise SystemExit("::error::The develop branch or merge result changed. Recheck the new candidate.")
        git("push", "origin", f"{target}:refs/heads/develop")
        print(f"Updated develop to {target}.")
        return

    if target != source:
        git("switch", "--detach", target)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"candidate={candidate}", file=output)
        if target != source:
            print("merge=true", file=output)


if __name__ == "__main__":
    main()
