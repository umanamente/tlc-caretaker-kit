"""Plan and prepare host releases locally. Only the publish command writes to GitHub."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build import ROOT, VERSION_CORE, SDK, INI, build_player, build_sdk


DIST = ROOT / "dist"
CHECKSUMS = "release-checksums.txt"
SDK_PATHS = ("sdk/CaretakerKitClient.lua", "sdk/CaretakerKitIni.lua")
SUBJECT = re.compile(r"(feat|fix|perf|revert|docs|refactor|test|build|ci|style|chore)"
                     r"(?:\(([^()\n]+)\))?(!)?: (.+)")
BREAKING = re.compile(r"^BREAKING[ -]CHANGE: (\S.*?)(?=^[\w-]+: |\Z)", re.M | re.S)
PATCH, MINOR, MAJOR = 1, 2, 3


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, encoding="utf-8").strip()


def manifest():
    return json.loads((ROOT / "project.json").read_text(encoding="utf-8"))


def stable_tag(tag, prefix="v"):
    if not re.fullmatch(re.escape(prefix) + VERSION_CORE, tag):
        raise ValueError(f"Invalid stable tag: {tag!r}")
    return tag


def latest(prefix):
    tags = run("git", "tag", "--merged", "HEAD", "--sort=-version:refname", "--list", prefix + "*")
    return next((t for t in tags.splitlines() if re.fullmatch(prefix + VERSION_CORE, t)), None)


@dataclass
class Change:
    scope: str
    bump: int
    summary: str
    migration: str
    host_bump: int


def classify(message):
    title, _, body = message.strip().partition("\n")
    match = SUBJECT.fullmatch(title)
    if not match:
        return None
    kind, scope, breaking, summary = match.groups()
    footer = BREAKING.search(body)
    bump = MAJOR if breaking or footer else {"feat": MINOR, "fix": PATCH, "perf": PATCH, "revert": PATCH}.get(kind, 0)
    if scope == "sdk" and bump == MAJOR and not footer:
        raise ValueError("Describe the SDK migration in a BREAKING CHANGE: footer")
    host_bump = 0 if scope == "sdk" else bump
    host_footer = re.findall(r"^Host-Change:[ \t]*(.*)$", body, re.M)
    if host_footer:
        levels = {"patch": PATCH, "minor": MINOR, "major": MAJOR}
        if scope != "sdk" or not bump or len(host_footer) != 1 or host_footer[0] not in levels:
            raise ValueError("Use Host-Change: patch, minor or major on a release-bearing (sdk) commit")
        host_bump = levels[host_footer[0]]
    return Change(scope or "", bump, summary, " ".join(footer[1].split()) if footer else "", host_bump)


def commits(base, paths=()):
    revision = base + "..HEAD" if base else "HEAD"
    log = run("git", "log", "--no-merges", "--reverse", "--format=%B%x00", revision, "--", *paths)
    return [msg.strip() for msg in log.split("\0") if msg.strip()]


def require_sdk(change):
    if not change or change.scope != "sdk" or not change.bump:
        raise ValueError("A distributed Lua module changed. Use a release-bearing (sdk) commit.")


def next_version(version, bump):
    if not bump:
        return version
    parts = list(map(int, version.split(".")))
    index = 3 - bump
    parts[index] += 1
    parts[index + 1:] = [0] * (2 - index)
    return ".".join(map(str, parts))


def bullets(changes):
    return [f"- {c.summary}" + (f"\n  Migration: {c.migration}" if c.migration else "") for c in changes]


def changes_since(tag, paths=()):
    changes = []
    for message in commits(tag, paths):
        subject = message.splitlines()[0]
        if subject == "chore(release): update changelogs" or re.fullmatch(r"chore\(release\): v" + VERSION_CORE, subject):
            continue
        change = classify(message)
        if change:
            changes.append(change)
    return changes


def changelog_changes(host_tag, sdk_tag):
    host = [c for c in changes_since(host_tag) if c.scope != "sdk" or c.host_bump]
    if sdk_tag:
        sdk = [c for c in changes_since(sdk_tag) if c.scope == "sdk"]
    else:
        # The initial import can contain the SDK, demos and guides in one unscoped commit.
        sdk = changes_since(None, ("sdk", "docs/developers", "demos"))
    return host, sdk


def plan(bootstrap=False):
    config = manifest()
    host, sdk = config["hostVersion"], config["clientVersion"]
    host_tag, sdk_tag = latest("v"), latest("sdk-v")
    if not host_tag and not sdk_tag:
        if not bootstrap:
            return None
        stable_tag("v" + host)
        stable_tag("sdk-v" + sdk, "sdk-v")
        host_changes, sdk_changes = changelog_changes(None, None)
        return dict(host=host, sdk=sdk, sdk_changed=True, bootstrap=True,
                    host_notes=bullets(host_changes), sdk_notes=bullets(sdk_changes))
    if bootstrap or (host_tag, sdk_tag) != ("v" + host, "sdk-v" + sdk):
        raise ValueError("Release tags and project.json must agree. Bootstrap is only for the first release.")
    host_changes, sdk_changes = changelog_changes(host_tag, sdk_tag)
    for message in commits(host_tag, SDK_PATHS):
        require_sdk(classify(message))
    sdk_bump = max((c.bump for c in sdk_changes), default=0)
    if not sdk_bump and run("git", "diff", "--name-only", sdk_tag, "HEAD", "--", *SDK_PATHS):
        raise ValueError("SDK bytes differ from the last tagged SDK without an SDK release classification")
    host_bump = max((c.host_bump for c in host_changes), default=0)
    if not (host_bump or sdk_bump):
        return None
    return dict(host=next_version(host, max(host_bump, PATCH)), sdk=next_version(sdk, sdk_bump),
                sdk_changed=bool(sdk_bump), bootstrap=False, host_notes=bullets(host_changes),
                sdk_notes=bullets(sdk_changes))


def write(path, content):
    path.write_text(content, encoding="utf-8", newline="\n")


def stamp(path, old, new):
    if old == new:
        return
    source = path.read_text(encoding="utf-8")
    if old not in source:
        raise ValueError(f"Missing version label {old!r} in {path}")
    write(path, source.replace(old, new))


def update_changelog(path, heading, notes):
    original = path.read_text(encoding="utf-8")
    preamble, *sections = re.split(r"(?=^## )", original, flags=re.M)
    kept = [section.rstrip() for section in sections
            if section.splitlines()[0] not in {"## Unreleased", "## " + heading}]
    if notes:
        kept.insert(0, f"## {heading}\n\n" + "\n".join(notes))
    result = "\n\n".join([preamble.rstrip(), *kept]) + "\n"
    if result != original:
        write(path, result)


def update_unreleased():
    host_changes, sdk_changes = changelog_changes(latest("v"), latest("sdk-v"))
    update_changelog(ROOT / "CHANGELOG.md", "Unreleased", bullets(host_changes))
    update_changelog(ROOT / "sdk/CHANGELOG.md", "Unreleased", bullets(sdk_changes))


def release_notes(version, text=None):
    if text is None:
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(version)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        raise ValueError(f"Missing host changelog section {version}")
    return match[1].strip() + "\n"


def game_compatibility_notes(config, version):
    target = config["testTarget"]
    # The original public tags recorded the build ID and loader revision only.
    game = target.get("gameVersion") or {27024100: "Update 7"}.get(target["steamBuild"])
    label = f"The Last Caretaker {game}" if game else "The Last Caretaker"
    lines = [f"- Targets {label} (Steam BuildID {target['steamBuild']}); UE4SS revision {target['ue4ssCommit']}."]
    tests = [test for test in config.get("gameplayTests", []) if test["hostVersion"] == version]
    for test in tests:
        lines.append(f"- Tested in game on The Last Caretaker {test['gameVersion']} "
                     f"(Steam BuildID {test['steamBuild']}); UE4SS revision {test['ue4ssCommit']}; "
                     f"{test['date']}.")
    if not tests:
        lines.append("- In-game testing: no successful test recorded for this release.")
    return lines


def prepare(selection, repository):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Expected a GitHub owner/repository")
    config = manifest()
    old_host, old_sdk = config["hostVersion"], config["clientVersion"]
    host, sdk = selection["host"], selection["sdk"]
    for filename, label in (
        ("src/CaretakerKit/Scripts/main.lua", 'local HOST_VERSION = "{}"'),
        ("README.md", "# Caretaker Kit {}"), ("README.md", "CaretakerKit-{}-player.zip"),
        ("docs/players/installation.md", "Caretaker Kit {} targets"),
        ("docs/players/installation.md", "CaretakerKit-{}-player.zip"),
    ):
        stamp(ROOT / filename, label.format(old_host), label.format(host))
    if selection["sdk_changed"]:
        for filename, label in (
            (SDK, "-- CaretakerKitClient {}"), (SDK, 'local CLIENT_VERSION = "{}"'),
            (INI, "-- CaretakerKitIni {}"), ("sdk/README.md", "# Caretaker Kit SDK {}"),
            ("README.md", "CaretakerKit-SDK-{}.zip"), ("docs/developers/quick-start.md", "CaretakerKit-SDK-{}.zip"),
            ("docs/developers/README.md", "SDK **{}**"), ("docs/developers/api.md", "SDK **{}**"),
            ("docs/developers/ai-integration.md", "Caretaker Kit SDK {} into"),
        ):
            stamp(ROOT / filename, label.format(old_sdk), label.format(sdk))
        config["sdkUrl"] = f"https://github.com/{repository}/releases/download/v{host}/CaretakerKit-SDK-{sdk}.zip"
        config["recommendedClient"] = sdk
    config.update(hostVersion=host, clientVersion=sdk)
    write(ROOT / "project.json", json.dumps(config, indent=2) + "\n")
    sdk_heading = sdk if selection["sdk_changed"] else "Unreleased"
    update_changelog(ROOT / "sdk/CHANGELOG.md", sdk_heading, selection["sdk_notes"])
    status = "updated to" if selection["sdk_changed"] else "unchanged at"
    update_changelog(ROOT / "CHANGELOG.md", host, [*selection["host_notes"], f"- Bundled SDK: {status} {sdk}.",
                                                    *game_compatibility_notes(config, host)])


def checksums(archives):
    return "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in archives)


def sdk_origin(config):
    name = f"CaretakerKit-SDK-{config['clientVersion']}.zip"
    match = re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/releases/download/(v" + VERSION_CORE +
                         ")/" + re.escape(name), config["sdkUrl"] or "")
    if not match:
        raise ValueError("The public SDK URL must identify the originating Kit release asset")
    return match[1], name


def package(record, sdk_archive=None):
    config = manifest()
    origin, name = sdk_origin(config)
    player = build_player(DIST)
    if origin == "v" + config["hostVersion"]:
        sdk = build_sdk(DIST)
    else:
        sdk_tag = "sdk-v" + config["clientVersion"]
        if run("git", "rev-parse", origin + "^{commit}") != run("git", "rev-parse", sdk_tag + "^{commit}"):
            raise ValueError("SDK and originating host tags must identify the same commit")
        expected = run("git", "show", origin + ":" + CHECKSUMS).splitlines()
        sdk = DIST / name
        with TemporaryDirectory(dir=DIST) as folder:
            candidate = Path(folder) / name
            if sdk_archive:
                shutil.copyfile(sdk_archive, candidate)
            else:
                run("gh", "release", "download", origin, "--pattern", name, "--dir", folder)
            if checksums([candidate]).strip() not in expected:
                raise ValueError("SDK ZIP differs from the checksum recorded in its originating release")
            candidate.replace(sdk)
    host_client = "Voyage/Binaries/Win64/ue4ss/Mods/CaretakerKit/Scripts/caretakerkit/" + SDK.name
    with ZipFile(player) as host, ZipFile(sdk) as bundled:
        if (host.read(host_client) != bundled.read("SDK/" + SDK.name)
                or INI.read_bytes() != bundled.read("SDK/" + INI.name)):
            raise ValueError("Distributed SDK modules differ from the tagged release")
    digest = checksums([player, sdk])
    if record:
        write(ROOT / CHECKSUMS, digest)
    elif (ROOT / CHECKSUMS).read_text(encoding="ascii") != digest:
        raise ValueError("Release assets differ from the checksums in the tagged commit")
    return [player, sdk]


def release_info(tag):
    result = subprocess.run(["gh", "release", "view", tag, "--json", "isDraft,assets"],
                            cwd=ROOT, capture_output=True, encoding="utf-8")
    if result.returncode and "release not found" in result.stderr.lower():
        return None
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def publish():
    config = manifest()
    tag = "v" + config["hostVersion"]
    if run("git", "rev-parse", tag + "^{commit}") != run("git", "rev-parse", "HEAD"):
        raise ValueError("Checkout must match the release tag")
    _, sdk_name = sdk_origin(config)
    archives = [DIST / f"CaretakerKit-{config['hostVersion']}-player.zip", DIST / sdk_name]
    if checksums(archives).strip() != run("git", "show", tag + ":" + CHECKSUMS):
        raise ValueError("Prepared archives must match the checksums in the release tag")
    info = release_info(tag)
    if info is None:
        notes = DIST / "release-notes.md"
        write(notes, release_notes(config["hostVersion"]) + "\nSHA-256\n\n" +
              "".join("    " + line + "\n" for line in checksums(archives).splitlines()))
        run("gh", "release", "create", tag, "--draft", "--verify-tag", "--title",
            f"Caretaker Kit {config['hostVersion']}", "--notes-file", str(notes))
        info = release_info(tag)
    assets = {a["name"]: a for a in info["assets"]}
    with TemporaryDirectory(dir=DIST) as folder:
        for archive in archives:
            asset = assets.get(archive.name)
            if asset and info["isDraft"] and asset["state"].lower() == "starter" and asset["size"] == 0:
                run("gh", "release", "delete-asset", tag, archive.name, "--yes")
                asset = None
            if not asset:
                run("gh", "release", "upload", tag, str(archive))
            run("gh", "release", "download", tag, "--pattern", archive.name, "--dir", folder)
            if (Path(folder) / archive.name).read_bytes() != archive.read_bytes():
                raise ValueError(f"Published asset differs from its tagged checksum: {archive.name}")
    if info["isDraft"]:
        run("gh", "release", "edit", tag, "--draft=false")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "prepare"):
        options = sub.add_parser(command)
        options.add_argument("--bootstrap", action="store_true")
        if command == "prepare":
            options.add_argument("--repository", required=True)
    pr = sub.add_parser("check-pr")
    pr.add_argument("base")
    pr.add_argument("head")
    pack = sub.add_parser("package")
    pack.add_argument("--record", action="store_true")
    pack.add_argument("--sdk-archive", type=Path, help="Verify and reuse an offline copy of the original asset")
    sub.add_parser("publish")
    sub.add_parser("changelog")
    args = parser.parse_args()
    if args.command == "check-pr":
        change = classify(os.environ["PR_TITLE"] + "\n\n" + os.environ.get("PR_BODY", ""))
        if not change:
            parser.error("Use a Conventional Commit title for the squash commit")
        if run("git", "diff", "--name-only", args.base + "..." + args.head, "--", *SDK_PATHS):
            require_sdk(change)
    elif args.command in {"plan", "prepare"}:
        selection = plan(args.bootstrap)
        print(json.dumps(selection, indent=2, ensure_ascii=True))
        if selection and args.command == "prepare":
            prepare(selection, args.repository)
            if "GITHUB_OUTPUT" in os.environ:
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as outputs:
                    print("tag=v" + selection["host"], file=outputs)
                    if selection["sdk_changed"]:
                        print("sdk_tag=sdk-v" + selection["sdk"], file=outputs)
    elif args.command == "changelog":
        update_unreleased()
    elif args.command == "package":
        print(checksums(package(args.record, args.sdk_archive)), end="")
    else:
        publish()


if __name__ == "__main__":
    main()
