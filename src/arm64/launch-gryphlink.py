#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Installed beside the private runtime. Always start the official shortcut."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def choose_monitor(root, bottle, wine, env):
    target = subprocess.run([root / "display"], capture_output=True, text=True)
    mode = target.stdout.strip()
    if target.returncode or not re.fullmatch(r"[01] -?\d+ -?\d+ \d+ \d+", mode):
        return "PA279CDV unavailable or ambiguous. Using saved game settings."
    prefs = (bottle / "user.reg").read_text(errors="replace")
    if mode.startswith("1 ") and '"UnitySelectMonitor_h17969598"=dword:00000000' in prefs:
        return "PA279CDV primary. Saved Unity monitor 0.\n" + mode
    pick = subprocess.run(wine + ["--no-gui", "--wait", root / "select-display.exe"]
                          + mode.split(), env=env)
    if pick.returncode:
        return "No unique match or saved Unity monitor. Using saved game settings."
    return "Matched PA279CDV in Wine.\n" + mode


def main():
    root = Path(__file__).resolve().parent
    bottle = root.parent
    receipt = json.loads((root / "reinstall.json").read_text())
    config = (bottle / "cxbottle.conf").read_text()
    if (f'"{receipt["id"]}"' not in config or str(root / "CrossOver") not in config
            or '"arm64"' not in config or '"27.0.0.41428"' not in config):
        raise SystemExit("Bottle changed. Run the ARM64 installer verification.")
    dll = root / "CrossOver/lib/wine/aarch64-windows/ntdll.dll"
    if hashlib.sha256(dll.read_bytes()).hexdigest() != receipt["library"]:
        raise SystemExit("Unexpected private Wine library. Run the ARM64 installer verification.")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CX_", "WINE", "DXMT_", "DYLD_", "ENDFIELD_", "FEX_"))}
    env["CX_BOTTLE_PATH"] = str(bottle.parent)
    wine = [str(root / "CrossOver/bin/wine"), "--bottle", bottle.name, "--no-update"]
    os.chdir(root)
    if receipt["proart"]:
        status = choose_monitor(root, bottle, wine, env)
        (root / "last-display.txt").write_text(status + "\n")
    link = "Arknights Endfield" if "--endfield" in sys.argv[1:] else "GRYPHLINK"
    args = wine + ["--wait-children", "--start", f"C:/users/Public/Desktop/{link}.lnk"]
    os.execve(wine[0], args, env)


if __name__ == "__main__":
    main()
