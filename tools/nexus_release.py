"""Select the verified player download for the existing Nexus Mods Main File."""
import argparse
import json
import os
from urllib.request import Request, urlopen

from release import CHECKSUMS, DIST, ROOT, checksums, run, stable_tag


def nexus_data(path):
    request = Request("https://api.nexusmods.com/v3/" + path, headers={
        "apikey": os.environ["NEXUSMODS_API_KEY"], "Accept": "application/json",
        "Application-Name": "Caretaker Kit Release", "Application-Version": "1.0.0",
    })
    with urlopen(request, timeout=30) as response:
        return json.load(response)["data"]


def needs_upload(version, mod_id, file_id):
    if not all(value.isascii() and value.isdecimal() and int(value) > 0 for value in (mod_id, file_id)):
        raise ValueError("Set the Nexus API mod and player file IDs")
    files = nexus_data(f"mods/{mod_id}/files")["mod_files"]
    if not any(str(file["id"]) == file_id for file in files):
        raise ValueError("The configured player file does not belong to this mod")
    versions = nexus_data(f"mod-files/{file_id}/versions")["versions"]
    target = tuple(map(int, version.split(".")))
    main_versions = [item["version"] for item in versions if item["category"] == "main"]
    for current in main_versions:
        if tuple(map(int, stable_tag("v" + current)[1:].split("."))) > target:
            raise ValueError("A newer Nexus Main File is already available")
    return version not in main_versions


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
    parser.add_argument("tag", type=stable_tag)
    tag = parser.parse_args().tag
    version = tag[1:]
    if needs_upload(version, os.environ["NEXUSMODS_MOD_ID"], os.environ["NEXUSMODS_FILE_ID"]):
        archive = download_player(tag)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("archive=" + archive.relative_to(ROOT).as_posix(), file=output)
            print("version=" + version, file=output)
    else:
        print(f"The player Main File already has version {version}.")
