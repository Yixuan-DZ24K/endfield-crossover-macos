#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install the build-specific world-loading fix into one local Endfield bottle."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

from arm64_41428 import BUILD, FIXED, LIBRARY, STOCK, repaired

SRC = Path(__file__).resolve().parents[1] / "src"
PRIVATE = ".endfield-runtime"
LAUNCHER = "launch-gryphlink.command"
CONFIGS = ("cxbottle.conf", "cxmenu.conf")
MENU = "desktopdata/cxmenu/cxmenu_macosx.plist"
SETTINGS = {
    "CX_GRAPHICS_BACKEND": "d3dmetal", "CX_X86_EMULATOR": "crossarch",
    "WINEMSYNC": "1", "WINEESYNC": "0", "WINEDXVK": "0",
    "D3DM_ENABLE_METALFX": "1", "DXMT_ENABLE_NVEXT": "1", "ENDFIELD_NOTCH_SAFE": "0",
}
LINKS = {
    "Desktop.C^3A_users_Public_Desktop/Arknights Endfield.lnk": " --endfield",
    "Desktop.C^3A_users_Public_Desktop/GRYPHLINK.lnk": "",
    "StartMenu.C^3A_ProgramData_Microsoft_Windows_Start+Menu/Programs/GRYPHLINK/GRYPHLINK.lnk": "",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def file(root, relative):
    path = root / relative
    require(path.is_file() and path.resolve() == path, f"Missing or linked file: {path}")
    return path


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sections(text):
    pieces = re.split(r"(?m)(?=^\[)", text)
    result = {}
    for piece in pieces:
        if not piece:
            continue
        name = piece.splitlines()[0].strip() if piece.startswith("[") else ""
        require(name not in result, f"Duplicate configuration section {name}")
        result[name] = piece
    return result


def value(section, key):
    matches = re.findall(r'(?m)^[ \t]*"' + re.escape(key) + r'"[ \t]*=[ \t]*(.*)$', section)
    require(len(matches) <= 1, f"Duplicate setting {key}")
    if not matches:
        return None
    match = re.fullmatch(r'"(.*)"', matches[0].strip())
    require(match, f"Unsupported setting {key}")
    return match[1]


def identity(config):
    info = sections(config).get("[Bottle]", "")
    for key, expected in (("WineArch", "arm64"), ("Preview", "1"), ("Version", BUILD),
                          ("Template", "win11_64")):
        require(value(info, key) == expected, f"Expected {key} = {expected}")
    uid = value(info, "BottleID")
    require(uid and re.fullmatch(r"[A-Za-z0-9-]+", uid), "Missing or invalid BottleID")
    return uid


def settings(root):
    return dict(SETTINGS, CX_ROOT=str(root / "CrossOver"))


def configure(text, root):
    parts = sections(text)
    header = "[EnvironmentVariables]"
    env = parts.get(header)
    require(env, f"Missing {header}")
    require(value(env, "CX_ROOT") is None, "Existing custom runtime. Inspect it before installing.")
    expected = settings(root)
    # Preserve unrelated lines and comments, including settings for other applications.
    for key in [*expected, "WINED3DMETAL"]:
        if value(env, key) is not None:
            env = re.sub(r'(?m)^[ \t]*"' + key + r'"[ \t]*=.*(?:\n|$)', "", env)
    parts[header] = env.rstrip() + "\n" + "".join(f'"{k}" = "{v}"\n' for k, v in expected.items())
    return "".join(parts.values())


def configure_menu(text, root):
    parts = sections(text)
    found = 0
    for name, suffix in LINKS.items():
        section = f"[{name}]"
        if section not in parts:
            continue
        old = parts[section]
        require(value(old, "Type") == "Windows" and value(old, "Command") is None,
                f"Custom menu entry: {name}")
        new = re.sub(r'(?m)^[ \t]*"Type"[ \t]*=[ \t]*"Windows"', '"Type" = "Raw"', old)
        parts[section] = new.rstrip() + f'\n"Command" = "\\"{root / LAUNCHER}\\"{suffix}"\n\n'
        found += 1
    require(found, "No supported GRYPHLINK shortcuts. Install the official desktop shortcuts first.")
    return "".join(parts.values())


def read_configs(bottle):
    return {name: file(bottle, name).read_bytes() for name in CONFIGS}


def plan(bottle, proart):
    require(not re.search(r'[\x00-\x1f"\\`$:]', str(bottle)) and not bottle.name.startswith("-"),
            "Use a normal bottle path without shell or CrossOver expansion characters.")
    root = bottle / PRIVATE
    file(bottle, "system.reg")  # CrossOver uses this marker to resolve a private bottle.
    file(bottle, "user.reg")
    original = read_configs(bottle)
    for relative in ("desktopdata", "desktopdata/cxmenu", MENU):
        path = bottle / relative
        require(not path.is_symlink(), f"Linked CrossOver menu path: {path}")
    config, menu = (original[name].decode("utf-8") for name in CONFIGS)
    uid = identity(config)
    require(digest(file(bottle, "drive_c/windows/system32/ntdll.dll")) == STOCK,
            "The bottle's original system32 library does not match this build.")
    file(bottle, "drive_c/Program Files/GRYPHLINK/Launcher.exe")
    file(bottle, "drive_c/Program Files/GRYPHLINK/games/Arknights Endfield/Endfield.exe")
    for name in LINKS:
        if f"[{name}]" in menu:
            file(bottle, "drive_c/users/Public/Desktop/" + name.rsplit("/", 1)[1])
    if proart:
        prefs = file(bottle, "user.reg").read_text(errors="replace")
        driver = re.search(r"(?ms)^\[Software\\\\Wine\\\\Mac Driver\].*?(?=^\[|\Z)", prefs)
        require(driver and '"RetinaMode"="y"' in driver[0], "Enable High Resolution Mode in CrossOver first.")
        require(shutil.which("x86_64-w64-mingw32-gcc"), "Install mingw-w64 for --proart.")
    changed = {"cxbottle.conf": configure(config, root).encode(),
               "cxmenu.conf": configure_menu(menu, root).encode()}
    return uid, original, changed


def stock_runtime(app):
    with file(app, "Contents/Info.plist").open("rb") as f:
        require(plistlib.load(f).get("CFBundleVersion") == BUILD, f"Requires Preview {BUILD}")
    runtime = app / "Contents/SharedSupport/CrossOver"
    for path in ("bin/cxmenu", "bin/wine", "bin/wineserver-arm64",
                 "lib/apple_gptk/wine/aarch64-windows/d3d11.dll",
                 "lib/apple_crossarchitecture/wine/aarch64-unix/libcrossarchitecture.so"):
        file(runtime, path)
    return runtime, repaired(file(runtime, LIBRARY).read_bytes())


def build_display(stage):
    subprocess.run(["/usr/bin/clang", "-arch", "arm64", "-fobjc-arc", "-I", SRC,
                    "-framework", "AppKit", "-framework", "CoreGraphics",
                    SRC / "arm64/display.m", "-o", stage / "display"], check=True)
    subprocess.run(["x86_64-w64-mingw32-gcc", "-O2", "-mwindows", SRC / "arm64/select-display.c",
                    "-o", stage / "select-display.exe", "-luser32", "-ladvapi32"], check=True)


def quiet(root):
    processes = subprocess.check_output(["/bin/ps", "-axo", "pid=,comm="], text=True)
    for line in processes.splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2:
            continue
        pid, command = fields
        if not command.lower().endswith(("/wineserver-arm64", "/wineserver-x86",
                                         "\\games.exe", "\\endfield.exe", "\\launcher.exe")):
            continue
        paths = subprocess.check_output(["/usr/sbin/lsof", "-p", pid, "-Fn"], text=True)
        require(not any(path.startswith("n" + str(root.parent) + "/")
                        for path in paths.splitlines()),
                "Quit this bottle's running apps and let Wine exit first.")


@contextmanager
def exclusive(bottle):
    lock = bottle / ".endfield-install.lock"
    lock.mkdir(mode=0o700)
    try:
        quiet(bottle / PRIVATE)
        yield
    finally:
        lock.rmdir()


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(data)
    try:
        shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def refresh(runtime, bottle):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CX_", "WINE", "DYLD_", "FEX_", "DXMT_"))}
    env["CX_BOTTLE_PATH"] = str(bottle.parent)
    subprocess.run([file(runtime, "bin/cxmenu"), "--scope", "private", "--bottle", bottle.name, "--install"],
                   env=env, check=True, timeout=60)


def verify_menu(bottle, installed):
    def commands(node):
        if isinstance(node, dict):
            if "Command" in node:
                yield node["Command"]
            for child in node.values():
                yield from commands(child)
    with file(bottle, MENU).open("rb") as f:
        exported = list(commands(plistlib.load(f)))
    launcher = bottle / PRIVATE / LAUNCHER
    source = sections(file(bottle, "cxmenu.conf").read_text())
    expected = [f'"{launcher}"{suffix}' for name, suffix in LINKS.items() if f"[{name}]" in source]
    actual = [c for c in exported if str(launcher) in c]
    require(expected and sorted(actual) == (sorted(expected) if installed else []),
            "CrossOver did not export the expected menu commands.")


def switch(bottle, runtime, original, desired, installed):
    require(read_configs(bottle) == original, "Settings changed during preparation. Stopping.")
    quiet(bottle / PRIVATE)
    try:
        for name in CONFIGS:
            replace(file(bottle, name), desired[name])
        refresh(runtime, bottle)
        require(read_configs(bottle) == desired, "Settings changed during menu export.")
        verify_menu(bottle, installed)
    except BaseException:
        for name in CONFIGS:
            path = file(bottle, name)
            if path.read_bytes() == desired[name]:
                replace(path, original[name])
        refresh(runtime, bottle)
        raise


def hashes(configs):
    return {name: sha256(data).hexdigest() for name, data in configs.items()}


def verify(bottle):
    root = bottle / PRIVATE
    configs = read_configs(bottle)
    config = configs["cxbottle.conf"].decode()
    uid = identity(config)
    env = sections(config).get("[EnvironmentVariables]", "")
    for key, expected in settings(root).items():
        require(value(env, key) == expected, f"Unexpected {key}")
    require(digest(file(root, "CrossOver/" + LIBRARY)) == FIXED, "Private Wine hash mismatch")
    require(digest(file(bottle, "drive_c/windows/system32/ntdll.dll")) == STOCK,
            "The original system32 library changed.")
    require(os.access(file(root, LAUNCHER), os.X_OK), "Missing executable launcher")
    require(os.access(file(root, "CrossOver/bin/wine"), os.X_OK), "Missing Wine wrapper")
    for link in LINKS:
        if f"[{link}]" in configs["cxmenu.conf"].decode():
            file(bottle, "drive_c/users/Public/Desktop/" + link.rsplit("/", 1)[1])
    verify_menu(bottle, True)
    if (root / "reinstall.json").exists():
        record = json.loads(file(root, "reinstall.json").read_text())
        require(record["id"] == uid and record["library"] == FIXED, "Wrong installation record")
        require(hashes(configs) == record["after"], "Bottle settings changed since installation")
        require(hashes(read_configs(root / "backup")) == record["before"], "Backup mismatch")
        for name in [LAUNCHER] + (["display", "select-display.exe"] if record["proart"] else []):
            require(digest(file(root, name)) == record["helpers"][name], f"Changed {name}")
    else:
        print("Manual installation. Use its own restore tool.")
    print(f"Verified configuration, menu and private ntdll.dll SHA-256 {FIXED}")


def archive(root):
    # Keep everything, including any user additions. Avoid reusing a fixed backup name.
    folder = Path(tempfile.mkdtemp(prefix=".endfield-inactive-", dir=root.parent))
    root.rename(folder / PRIVATE)
    print(f"Inactive files retained in {folder}")


def install(bottle, runtime, fixed, proart):
    root = bottle / PRIVATE
    if os.path.lexists(root):
        verify(bottle)
        if proart:
            file(root, "display")
            file(root, "select-display.exe")
        print("Already installed. No changes made.")
        return
    uid, original, changed = plan(bottle, proart)
    with exclusive(bottle):
        with tempfile.TemporaryDirectory(dir=bottle, prefix=".endfield-stage-") as folder:
            stage = Path(folder) / PRIVATE
            stage.mkdir(mode=0o700)
            backup = stage / "backup"
            backup.mkdir(mode=0o700)
            for name in CONFIGS:
                (backup / name).write_bytes(original[name])
            require(read_configs(backup) == original, "Backup write failed.")
            target = stage / "CrossOver"
            subprocess.run(["/usr/bin/ditto", runtime, target], check=True)
            dll = file(target, LIBRARY)
            require(digest(dll) == STOCK and sha256(fixed).hexdigest() == FIXED,
                    "Unexpected runtime copy or repair")
            replace(dll, fixed)
            require(digest(dll) == FIXED, "Private library write failed.")
            shutil.copyfile(SRC / "arm64/launch-gryphlink.py", stage / LAUNCHER)
            (stage / LAUNCHER).chmod(0o755)
            helpers = [LAUNCHER]
            if proart:
                build_display(stage)
                helpers += ["display", "select-display.exe"]
            record = {"id": uid, "library": FIXED, "proart": proart,
                      "before": hashes(original), "after": hashes(changed),
                      "helpers": {name: digest(stage / name) for name in helpers}}
            (stage / "reinstall.json").write_text(json.dumps(record, indent=2) + "\n")
            require(not os.path.lexists(root), "Another runtime appeared during staging.")
            stage.rename(root)
        try:
            switch(bottle, runtime, original, changed, True)
        except BaseException:
            if read_configs(bottle) == original:
                archive(root)
            raise
        verify(bottle)


def restore(bottle, runtime):
    root = bottle / PRIVATE
    require((root / "reinstall.json").exists(),
            "No managed installation. Use the original installation's rollback tool.")
    with exclusive(bottle):
        record = json.loads(file(root, "reinstall.json").read_text())
        previous = read_configs(root / "backup")
        current = read_configs(bottle)
        require(hashes(previous) == record["before"], "Original backup changed. Stopping.")
        require(hashes(current) == record["after"], "Preserving newer settings. Review the backup.")
        for configs in (previous, current):
            require(identity(configs["cxbottle.conf"].decode()) == record["id"], "Wrong bottle")
        switch(bottle, runtime, current, previous, False)
        archive(root)
        print("Restored original settings and shortcuts. Game preferences are preserved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "install", "verify", "restore"])
    parser.add_argument("bottle", type=Path, help="Path to the existing Endfield bottle")
    parser.add_argument("--app", type=Path, default=Path("/Applications/CrossOver Preview.app"))
    parser.add_argument("--proart", action="store_true", help="Build the optional PA279CDV selector")
    args = parser.parse_args()
    require(not args.proart or args.action in ("check", "install"),
            "Use --proart with check or install only.")
    bottle = args.bottle.expanduser().resolve(strict=True)
    app = args.app.expanduser().resolve(strict=True)
    require(app not in bottle.parents and bottle not in app.parents and bottle != app,
            "The app and bottle must be separate directories.")
    if args.action == "restore":
        restore(bottle, app / "Contents/SharedSupport/CrossOver")
        return
    runtime, fixed = stock_runtime(app)
    if args.action == "verify":
        verify(bottle)
    elif args.action == "check":
        require(not os.path.lexists(bottle / PRIVATE), "Private runtime exists. Use verify.")
        quiet(bottle / PRIVATE)
        plan(bottle, args.proart)
        print(f"Ready for Preview {BUILD}. No bottle changes made.")
        print(f"Expected private ntdll.dll SHA-256 {FIXED}")
        print("Install will back up and update cxbottle.conf and cxmenu.conf, then refresh shortcuts.")
    else:
        install(bottle, runtime, fixed, args.proart)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"Endfield: {error}")
