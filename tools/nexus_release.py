"""Select the verified player download for the existing Nexus Mods Main File."""
import argparse
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from release import CHECKSUMS, DIST, ROOT, checksums, game_compatibility_notes, manifest, release_notes, run, stable_tag


def nexus_request(path, payload=None):
    headers = {
        "apikey": os.environ["NEXUSMODS_API_KEY"], "Accept": "application/json",
        "Application-Name": "Caretaker Kit Release", "Application-Version": "1.0.0",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    request = Request("https://api.nexusmods.com/v3/" + path, headers=headers, data=data)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def nexus_data(path):
    return nexus_request(path)["data"]


def file_versions(mod_id, file_id):
    if not all(value.isascii() and value.isdecimal() and int(value) > 0 for value in (mod_id, file_id)):
        raise ValueError("Set the Nexus API mod and player file IDs")
    files = nexus_data(f"mods/{mod_id}/files")["mod_files"]
    if not any(str(file["id"]) == file_id for file in files):
        raise ValueError("The configured player file does not belong to this mod")
    return nexus_data(f"mod-files/{file_id}/versions")["versions"]


def needs_upload(version, mod_id, file_id):
    versions = file_versions(mod_id, file_id)
    target = tuple(map(int, version.split(".")))
    main_versions = [item["version"] for item in versions if item["category"] == "main"]
    for current in main_versions:
        if tuple(map(int, stable_tag("v" + current)[1:].split("."))) > target:
            raise ValueError("A newer Nexus Main File is already available")
    return version not in main_versions


def tagged_notes(tag):
    version = stable_tag(tag)[1:]
    config = json.loads(run("git", "show", tag + ":project.json"))
    if config["hostVersion"] != version:
        raise ValueError("Tag and host version disagree")
    notes = release_notes(version, run("git", "show", tag + ":CHANGELOG.md") + "\n")
    lines = notes.splitlines() + game_compatibility_notes(config, version)
    historical_check = manifest().get("historicalPreReleaseChecks", {}).get(version)
    if historical_check:
        lines.append(historical_check)
    return list(dict.fromkeys(re.sub(r"^- ", "", line.strip()) for line in lines if line.strip()))


def existing_notes(mod_id, version):
    path = f"mods/{mod_id}/changelogs"
    page, count = 1, 0
    while True:
        response = nexus_request(f"{path}?page={page}&page_size=100")
        records = response["data"]
        for record in records:
            if record["version"] == version:
                return {line.strip() for entry in record["entries"] for line in entry.splitlines() if line.strip()}
        count += len(records)
        total = response["meta"]["total_count"]
        if count == total:
            return set()
        if not records or count > total:
            raise ValueError("Nexus returned incomplete changelog pagination")
        page += 1


def sync_changelog(tag, mod_id):
    version = stable_tag(tag)[1:]
    expected = tagged_notes(tag)
    present = existing_notes(mod_id, version)
    missing = [line for line in expected if line not in present]
    if missing:
        try:
            nexus_request(f"mods/{mod_id}/changelogs", {"version": version, "changelog": "\n".join(missing)})
        except HTTPError as exc:
            if exc.code < 500:
                raise
            print("Nexus returned an uncertain changelog response. Checking the saved entry.")
        except OSError:
            print("Nexus returned an uncertain changelog response. Checking the saved entry.")
        for delay in (0, 2, 5, 10):
            time.sleep(delay)
            if set(expected) <= existing_notes(mod_id, version):
                break
        else:
            raise ValueError(f"Nexus did not confirm the changelog for {version}")
    print(f"Verified Nexus changelog for {version} ({len(expected)} lines).")


def backfill_changelogs(mod_id, file_id, tag=None):
    versions = {item["version"] for item in file_versions(mod_id, file_id)}
    tags = [stable_tag(tag)] if tag else [
        t for t in run("git", "tag", "--merged", "HEAD", "--sort=version:refname", "--list", "v*").splitlines()
        if re.fullmatch(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", t)
    ]
    for entry in tags:
        if entry[1:] not in versions:
            raise ValueError(f"Nexus has no published file for {entry}")
        sync_changelog(entry, mod_id)


def download_player(tag):
    version = stable_tag(tag)[1:]
    name = f"CaretakerKit-{version}-player.zip"
    DIST.mkdir(exist_ok=True)
    run("gh", "release", "download", tag, "--pattern", name, "--dir", str(DIST), "--clobber")
    archive = DIST / name
    if checksums([archive]).strip() not in run("git", "show", tag + ":" + CHECKSUMS).splitlines():
        raise ValueError("Player ZIP differs from the checksum in the release tag")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "verify", "backfill"))
    parser.add_argument("tag", nargs="?", type=stable_tag)
    args = parser.parse_args()
    mod_id, file_id = os.environ["NEXUSMODS_MOD_ID"], os.environ["NEXUSMODS_FILE_ID"]
    if args.phase == "backfill":
        backfill_changelogs(mod_id, file_id, args.tag)
    elif not args.tag:
        parser.error("prepare and verify require a host tag")
    elif args.phase == "verify":
        if needs_upload(args.tag[1:], mod_id, file_id):
            raise ValueError(f"Nexus has not confirmed the Main File for {args.tag}")
        sync_changelog(args.tag, mod_id)
    elif needs_upload(args.tag[1:], mod_id, file_id):
        archive = download_player(args.tag)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("archive=" + archive.relative_to(ROOT).as_posix(), file=output)
            print("version=" + args.tag[1:], file=output)
    else:
        print(f"The player Main File already has version {args.tag[1:]}.")
