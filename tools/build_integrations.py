"""Combine local integration builds without changing the installed game."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from build import ROOT, SDK, payload


MODS = "Voyage/Binaries/Win64/ue4ss/Mods/"


def collect():
    manifest, host = payload()
    files = {f"Voyage/Binaries/Win64/ue4ss/{name}": content for name, content in host.items()
             if name.startswith("Mods/CaretakerKit/")}
    for project, stem, module, source_prefix, destination in (
        ("PaintManager-public", "PaintManager", "paintmanager", "ue4ss/Mods/PaintManager/", MODS + "PaintManager/"),
        ("ShipNetAutomation-caretakerkit-local", "ShipNetAutomation", "shipnet", "Voyage/", "Voyage/"),
    ):
        root = ROOT.parent / project
        version = json.loads((root / "mod.json").read_text(encoding="utf-8"))["version"]
        with ZipFile(root / "dist" / f"{stem}-{version}.zip") as package:
            for item in package.infolist():
                if item.filename.startswith(source_prefix) and not item.is_dir():
                    files[destination + item.filename.removeprefix(source_prefix)] = package.read(item)
        # Keep each mod's packaged game assets and use its current local integration.
        scripts = f"{MODS}{stem}/Scripts/"
        if f"{module}.caretakerkit".encode() not in files.get(scripts + "main.lua", b""):
            raise ValueError(f"{project} archive needs a local build with its CaretakerKit entry point")
        adapter = f"{module}/caretakerkit.lua"
        integration_scripts = [adapter]
        if module == "paintmanager":
            integration_scripts.extend(("main.lua", f"{module}/ui_preferences.lua"))
        for relative in integration_scripts:
            files[scripts + relative] = (root / "src" / stem / "Scripts" / relative).read_bytes()
        files[scripts + f"{module}/vendor/CaretakerKitClient.lua"] = SDK.read_bytes()
    shark = ROOT.parent / "SharkLure/src/SharkLure"
    for path in sorted((shark / "Scripts").rglob("*.lua")):
        files[MODS + "SharkLure/" + path.relative_to(shark).as_posix()] = path.read_bytes()
    files[MODS + "SharkLure/Scripts/sharklure/vendor/CaretakerKitClient.lua"] = SDK.read_bytes()
    files[MODS + "SharkLure/enabled.txt"] = b""
    for name in ("README.md", "LICENSE", "BUILDINFO.json"):
        files[name] = host[name]
    files.update({name: content for name, content in host.items() if name.startswith(("docs/", "SDK/"))})
    for mod in ("CaretakerKit", "PaintManager", "SharkLure", "ShipNetAutomation"):
        prefix = MODS + mod + "/"
        if prefix + "Scripts/main.lua" not in files or prefix + "enabled.txt" not in files:
            raise ValueError(f"Incomplete packaged mod: {mod}")
        copies = [data for name, data in files.items() if name.startswith(prefix) and name.endswith("CaretakerKitClient.lua")]
        if copies != [SDK.read_bytes()]:
            raise ValueError(f"Packaged vendor SDK differs: {mod}")
    return manifest, files


def main():
    manifest, files = collect()
    path = ROOT / "dist" / f"CaretakerKit-{manifest['hostVersion']}-local-integrations.zip"
    path.parent.mkdir(exist_ok=True)
    with ZipFile(path, "w") as package:
        for name, content in sorted(files.items()):
            package.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as package:
        if package.testzip() is not None or set(package.namelist()) != set(files):
            raise ValueError("Integration ZIP verification failed")
    print(path)


if __name__ == "__main__":
    main()
