from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / "sdk/CaretakerKitClient.lua"
INI = SDK.with_name("CaretakerKitIni.lua")
ICON_CATALOG = "CaretakerKit-IconCatalog.html"
DEMOS = {"CaretakerKitDemoAlpha": "ck_demo_alpha", "CaretakerKitDemoBeta": "ck_demo_beta", "BeaconLog": "beacon_log"}
VERSION_COMPONENT = r"(?:0|[1-9][0-9]*)"
VERSION_CORE = rf"{VERSION_COMPONENT}\.{VERSION_COMPONENT}\.{VERSION_COMPONENT}"


def icon_catalog(data):
    items = []
    for name, icon in json.loads(data).items():
        items.append(
            f'<li><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{escape(icon["path"])}"/></svg>'
            f'<div><strong>{escape(icon["label"])}</strong><code>{escape(name)}</code></div></li>'
        )
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Caretaker Kit icon catalog</title>
<style>
  * {{ box-sizing: border-box }}
  body {{ margin: 0; padding: clamp(20px, 5vw, 54px); background: #0a2024; color: #ebf4ee;
    font: 16px/1.5 system-ui, sans-serif }}
  main {{ max-width: 850px; margin: auto }}
  h1 {{ margin: 0; font-size: clamp(27px, 5vw, 38px); line-height: 1.2 }}
  p {{ color: #afc7c1; margin: 14px 0 25px }}
  ul {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 244px), 1fr));
    gap: 10px; margin: 0; padding: 0; list-style: none }}
  li {{ display: flex; align-items: center; gap: 14px; padding: 12px 15px; min-height: 72px;
    border: 1px solid #426268; border-radius: 6px; background: #112e33 }}
  svg {{ width: 28px; height: 28px; flex: none; fill: none; stroke: #88e1cb;
    stroke-width: 1.65; stroke-linecap: round; stroke-linejoin: round }}
  li code {{ display: block; color: #a9cdc3; font-size: 0.88em }}
</style>
<main>
  <h1>Caretaker Kit icon catalog</h1>
  <p>Pass an icon ID to <code>mod.ui.setIcon("paint")</code>.</p>
  <ul>{"".join(items)}</ul>
</main>
""".encode("utf-8")


def compatibility_manifest(manifest):
    recommended = manifest["recommendedClient"]
    if not isinstance(recommended, str) or len(recommended) > 48 or not re.fullmatch(VERSION_CORE, recommended):
        raise ValueError("recommendedClient must be a stable major.minor.patch version")

    url = manifest.get("sdkUrl")
    if url is not None:
        if (not isinstance(url, str) or not re.fullmatch(r"[A-Za-z0-9._~:/?\#\[\]@!$&'()*+,;=%-]{1,512}", url)
                or re.search(r"%(?![0-9A-Fa-f]{2})", url)):
            raise ValueError("sdkUrl must be an absolute HTTPS URL without credentials")
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.netloc.endswith(":") or parts.port == 0):
            raise ValueError("sdkUrl must be an absolute HTTPS URL without credentials")
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", parts.hostname):
            raise ValueError("sdkUrl must contain a valid public DNS name")
    values = {"recommendedClient": recommended, "sdkUrl": url}
    fields = "".join(f"    {key} = {json.dumps(value)},\n" for key, value in values.items() if value is not None)
    return ("return {\n" + fields + "}\n").encode("ascii")


def client_version(client):
    match = re.match(rb'-- CaretakerKitClient (\S+)\r?\n(?:--[^\n]*\n)*\s*local CLIENT_VERSION = "([^"]+)"', client)
    return match.groups() if match else ()


def host_payload(manifest=None):
    manifest = dict(manifest) if manifest is not None else json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
    client = SDK.read_bytes()
    if client_version(client) != (manifest["clientVersion"].encode(),) * 2:
        raise ValueError("SDK comment, CLIENT_VERSION and project.json must agree")
    files = {}
    for path in sorted((ROOT / "src/CaretakerKit/Scripts").rglob("*.lua")):
        files[f"Mods/{path.relative_to(ROOT / 'src').as_posix()}"] = path.read_bytes()
    for name in ("wheel.html", "wheel_settings.js", "game_input.css", "themes.css", "mod_icons.json", "mod_categories.json",
                 "mod_list.js", "mod_list.css", "mods.js", "localization.js", "game_keys.js"):
        path = ROOT / "src/CaretakerKit/UI" / name
        files[f"Mods/CaretakerKit/UI/{name}"] = path.read_bytes()
    # Reuse the reviewed prototype markup and stylesheet in the installed window.
    prototype = ROOT / "tools/prototypes/mod-settings"
    for source, name in (("index.html", "mods.html"), ("settings.css", "mods.css"),
                         ("shortcut.js", "shortcut.js")):
        content = (prototype / source).read_bytes()
        if source == "index.html":
            content = content.replace(b"../../../src/CaretakerKit/UI/localization.js", b"localization.js")
        elif source == "settings.css":
            # The embedded settings window cannot load external stylesheets.
            content = content.replace(b'@import "../../../src/CaretakerKit/UI/themes.css";',
                                      files["Mods/CaretakerKit/UI/themes.css"])
        files[f"Mods/CaretakerKit/UI/{name}"] = content
    for name in ("wheel-preview", "wheel-preview-ru"):
        preview = ROOT / "src/CaretakerKit/UI" / f"{name}.webp"
        files[f"Mods/CaretakerKit/UI/{name}.b64"] = b64encode(preview.read_bytes())
    symbols = ROOT / "src/CaretakerKit/UI/wheel-preview-symbols.svg"
    files["Mods/CaretakerKit/UI/wheel-preview-symbols.b64"] = b64encode(symbols.read_bytes())
    main = files["Mods/CaretakerKit/Scripts/main.lua"]
    host_version = re.search(rb'local HOST_VERSION = "([^"]+)"', main)
    if not host_version or host_version.group(1).decode() != manifest["hostVersion"]:
        raise ValueError("HOST_VERSION and project.json must agree")
    files["Mods/CaretakerKit/Scripts/caretakerkit/CaretakerKitClient.lua"] = client
    files["Mods/CaretakerKit/Scripts/caretakerkit/manifest.lua"] = compatibility_manifest(manifest)
    files["Mods/CaretakerKit/enabled.txt"] = b""
    manifest["clientSha256"] = sha256(client).hexdigest()
    files["BUILDINFO.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    return manifest, files


def packaged_guide(path):
    data = path.read_bytes()
    for up in (b"](../../", b"](../../../"):  # guides in docs/developers and in its api/ folder
        data = data.replace(up + b"demos/", up + b"Mods/").replace(up + b"sdk/", up + b"SDK/")
    return data


def sdk_payload(manifest):
    client = SDK.read_bytes()
    ini = INI.read_bytes()
    version = manifest["clientVersion"]
    if ini.splitlines()[:1] != [f"-- CaretakerKitIni {version}".encode("ascii")]:
        raise ValueError("INI codec header and SDK version must agree")
    if not re.fullmatch(VERSION_CORE, version) or client_version(client) != (version.encode(),) * 2:
        raise ValueError("SDK comment, CLIENT_VERSION and project.json must agree")
    files = {
        "README.md": (f"# Caretaker Kit SDK {version}\n\n"
                      "Copy `SDK/CaretakerKitClient.lua` into your mod's private Lua module and include "
                      "the MIT license. Copy `SDK/CaretakerKitIni.lua` when using the INI codec.\n\n"
                      "[Integration guide](SDK/README.md) · [Quick start](docs/developers/quick-start.md) · "
                      "[Developer guides](docs/developers/README.md) · [SDK changelog](SDK/CHANGELOG.md)\n").encode(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        f"SDK/{SDK.name}": client,
        f"SDK/{INI.name}": ini,
        "SDK/README.md": SDK.with_name("README.md").read_bytes(),
        "SDK/CHANGELOG.md": SDK.with_name("CHANGELOG.md").read_bytes(),
        f"SDK/{ICON_CATALOG}": icon_catalog((ROOT / "src/CaretakerKit/UI/mod_icons.json").read_bytes()),
        "BUILDINFO.json": (json.dumps({"clientVersion": version, "clientSha256": sha256(client).hexdigest()},
                                     indent=2) + "\n").encode(),
    }
    for name, module in DEMOS.items():
        prefix = f"Mods/{name}/Scripts"
        scripts = ROOT / "demos" / name / "Scripts"
        for source in sorted(scripts.rglob("*.lua")):
            files[f"{prefix}/{source.relative_to(scripts).as_posix()}"] = source.read_bytes()
        files[f"{prefix}/{module}/vendor/CaretakerKitClient.lua"] = client
        files[f"Mods/{name}/LICENSE-CaretakerKit"] = files["LICENSE"]
        files[f"Mods/{name}/enabled.txt"] = b""
    files[f"Mods/BeaconLog/Scripts/beacon_log/vendor/{INI.name}"] = ini
    files["Mods/BeaconLog/config.default.ini"] = (ROOT / "demos/BeaconLog/config.default.ini").read_bytes()
    for path in (ROOT / "docs/developers").rglob("*"):
        if path.is_file():
            data = packaged_guide(path) if path.suffix == ".md" else path.read_bytes()
            files[path.relative_to(ROOT).as_posix()] = data
    return files


def payload():
    manifest, host = host_payload()
    files = sdk_payload(manifest)
    files.update(host)
    files["README.md"] = (ROOT / "README.md").read_bytes()
    banner = "docs/assets/readme-banner.png"
    files[banner] = (ROOT / banner).read_bytes()
    files["AGENTS.md"] = (ROOT / "AGENTS.md").read_bytes()
    files["project.json"] = (ROOT / "project.json").read_bytes()
    for path in sorted((ROOT / "docs").rglob("*.md")):
        name = path.relative_to(ROOT).as_posix()
        if name not in files:
            files[name] = packaged_guide(path)
    return manifest, files


def write_archive(archive, files):
    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as folder:
        candidate = Path(folder) / archive.name
        with ZipFile(candidate, "w") as package:
            for name, content in sorted(files.items()):
                entry = ZipInfo(name)
                entry.create_system = 0
                package.writestr(entry, content, compress_type=ZIP_DEFLATED)
        with ZipFile(candidate) as package:
            if package.namelist() != sorted(files) or any(package.read(name) != data for name, data in files.items()):
                raise ValueError("Package verification failed")
        candidate.replace(archive)


def build_player(out, manifest=None):
    manifest, host = host_payload(manifest)
    ue4ss = "Voyage/Binaries/Win64/ue4ss/"
    mod = ue4ss + "Mods/CaretakerKit/"
    files = {ue4ss + name: data for name, data in host.items() if name.startswith("Mods/CaretakerKit/")}
    files[mod + "LICENSE"] = host["LICENSE"]
    files[mod + "BUILDINFO.json"] = host["BUILDINFO.json"]
    files[mod + "installation.md"] = (ROOT / "docs/players/installation.md").read_bytes()
    archive = out / f"CaretakerKit-{manifest['hostVersion']}-player.zip"
    write_archive(archive, files)
    return archive


def build_sdk(out):
    manifest = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
    archive = out / f"CaretakerKit-SDK-{manifest['clientVersion']}.zip"
    write_archive(archive, sdk_payload(manifest))
    return archive


def main():
    parser = ArgumentParser()
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--player", action="store_true", help="Build only the game-root ZIP for players")
    target.add_argument("--sdk", action="store_true", help="Build the developer SDK, guides and examples")
    args = parser.parse_args()
    out = ROOT / "dist"
    if args.player or args.sdk:
        archive = build_player(out) if args.player else build_sdk(out)
        print(f"{archive}  SHA-256 {sha256(archive.read_bytes()).hexdigest()}")
        return
    manifest, files = payload()
    archive = out / f"CaretakerKit-{manifest['hostVersion']}-prototype.zip"
    copies = [data for name, data in files.items() if name.endswith("/CaretakerKitClient.lua")]
    if copies != [SDK.read_bytes()] * (2 + len(DEMOS)):
        raise ValueError("Packaged SDK copies differ")
    write_archive(archive, files)
    client = out / SDK.name
    client.write_bytes(SDK.read_bytes())
    (out / INI.name).write_bytes(INI.read_bytes())
    (out / ICON_CATALOG).write_bytes(files[f"SDK/{ICON_CATALOG}"])
    (out / f"{SDK.name}.sha256").write_text(f"{manifest['clientSha256']}  {SDK.name}\n", encoding="ascii")
    print(archive)
    print(f"{client} {manifest['clientSha256']}")


if __name__ == "__main__":
    main()
