# Reinstall Endfield on CrossOver Preview ARM64

Use this guide for **CrossOver Preview 20261211, build 27.0.0.41428** on Apple Silicon. It covers the GRYPHLINK edition and a Windows 11 ARM64 bottle. It includes the fix for a freeze about two-thirds of the way through loading a world after sign-in.

The installer builds a private copy of your licensed runtime from local files. You need about 2 GB of free space beyond the game. No CrossOver or game binaries are distributed. For the earlier Intel 26.3 setup with a notched display, see [manual integration](INTEGRATION.md).

## 1. Prepare the bottle

1. Install the matching CrossOver Preview app and create a dedicated **Windows 11 ARM64** bottle. Use the name **Arknights Endfield** or substitute your own path below.
2. Install GRYPHLINK and Endfield in their default Windows locations. Keep the GRYPHLINK and Endfield desktop shortcuts. The official launcher must finish installing the game before the check will pass.
3. Enable **High Resolution Mode** in CrossOver for the ProArt setup. In macOS Displays, make **PA279CDV** the main display with mirroring off. The tested arrangement was 3840 × 2160 at 120 Hz, scaled to 1920 × 1080 points. The installer does not change system display settings.
4. Exit the game, fully quit GRYPHLINK, and shut down this bottle in CrossOver. Quit CrossOver Preview while installing. Closing the launcher window alone may leave it running in the tray.

Use Python 3.9 or later. The installed launcher uses `/usr/bin/python3`. Install the Xcode Command Line Tools with `xcode-select --install` if needed. The optional ProArt helpers also require Clang and the MinGW-w64 compiler `x86_64-w64-mingw32-gcc`. Homebrew users can install the latter with `brew install mingw-w64`.

## 2. Check and install

From Terminal, clone this repository once. If you already have the checkout, enter it and update your clean main branch with `git pull --ff-only`.

```sh
git clone https://github.com/Yixuan-DZ24K/endfield-crossover-macos.git
cd endfield-crossover-macos
```

Set `BOTTLE` to the directory that contains `cxbottle.conf`, **one level above** `drive_c`. This example uses a volume called Data. For a default installation, use `BOTTLE="$HOME/Library/Application Support/CrossOver/Bottles/Arknights Endfield"` instead.

```sh
BOTTLE="/Volumes/Data/CrossOver/Bottles/Arknights Endfield"
python3 scripts/endfield.py check "$BOTTLE" --proart
```

The check calculates the final library hash in memory. Continue only if it reports **Ready**. Use the same Terminal session for the remaining commands.

```sh
python3 scripts/endfield.py install "$BOTTLE" --proart
python3 scripts/endfield.py verify "$BOTTLE"
```

- Omit `--proart` from both check and install to leave monitor selection to the game. This also skips the two compiler steps.
- If the app is elsewhere, pass `--app "/path/to/CrossOver Preview.app"` to each command. The default is `/Applications/CrossOver Preview.app`.
- A new bottle has a new ID. The script reads it locally. Never copy another bottle's configuration files or private runtime into a fresh installation.
- If a private runtime already exists, run `verify` first. A successful repeat install is a no-op. To change profiles on a managed install, restore before installing again.

The installer checks the app version, bottle type, original system32 library and source hash. It stages a copy with `ditto`, verifies the repair, saves both original configuration files and refreshes the CrossOver menu. It leaves the app, game files, Windows shortcuts and system32 library in place. All added files live under `.endfield-runtime` inside this bottle.

## 3. Launch and verify world loading

1. Open CrossOver Preview and choose the bottle's **Arknights Endfield** or **GRYPHLINK** icon. If the menu needs refreshing, use `"$BOTTLE/.endfield-runtime/launch-gryphlink.command" --endfield` directly.
2. In GRYPHLINK, select **Launch with DirectX 11**, then click **Play**. CrossOver uses **D3DMetal** to run DirectX 11. Keep CrossArch, MSync, MetalFX and Retina enabled.
3. After shader compilation, click **Continue** and enter the world. Confirm the loading screen clears and the world or in-game menus respond. The installer verifies files and menu entries. Only launching the game tests this step.
4. With `--proart`, check the last display decision with `cat "$BOTTLE/.endfield-runtime/last-display.txt"`. The tested primary arrangement reports `1 0 0 3840 2160`. The helper excludes the internal panel and leaves the saved choice alone if it cannot identify a unique match. On first launch, Unity may not have created a monitor preference yet. Keep the ProArt primary and launch again after a normal exit if needed.

For a live check, run these commands with Endfield open. The first command should show Direct3D 11. The second should show the private `ntdll.dll` and Apple's D3DMetal framework on **Endfield.exe**. A running launcher alone is insufficient.

```sh
grep 'Forcing GfxDevice' "$BOTTLE/drive_c/users/crossover/AppData/LocalLow/Gryphline/Endfield/Player.log"
ps -axo pid=,comm= | awk '/GRYPHLINK.*Endfield[.]exe$/ {print $1}' |
while read -r pid; do
  lsof -p "$pid" -Fn | grep -E '/[.]endfield-runtime/.*/(ntdll[.]dll|D3DMetal|d3d11[.]dll)$'
done
```

The optional selector can update only the existing Unity monitor number. It does not force resolution, refresh rate or an in-game quality preset. The tested Metal HUD showed 2560 × 1440 temporal input and 3840 × 2160 output. A 120 Hz display does not guarantee 120 FPS.

## 4. Restore or reinstall later

After quitting the bottle, run the following from the repository directory.

```sh
python3 scripts/endfield.py restore "$BOTTLE"
```

This restores the original `cxbottle.conf` and `cxmenu.conf`, exports the original shortcuts and moves the private runtime into a hidden `.endfield-inactive-*` folder inside the bottle. It preserves game data and current game preferences, including the last monitor choice. The retained folder uses about 2 GB. Once the original configuration works, you can archive it separately.

| Situation | Action |
| --- | --- |
| Reinstalled only the game | Run `verify`. If the original menu or shortcuts have been regenerated, compare the current files with the backup before making changes. |
| Recreated the entire bottle | Complete steps 1–3 with its new path and ID. |
| Moving the bottle or updating CrossOver | Restore first. Repeat the check after the move or update. The private runtime is tied to a specific build and path. |
| Unsupported build or hash | Stop. Use the matching licensed build or wait for a separately validated update. Do not skip the checks. |
| Custom runtime, changed settings or damaged backup | The script refuses to overwrite it. Inspect `.endfield-runtime/backup` and `reinstall.json`. Preserve newer edits. A manual installation without that receipt uses its own restore tool. |
| Interrupted installation | Once no installer is running, inspect the backup and current files. Remove an empty stale `.endfield-install.lock` with `rmdir` only after checking. Run `verify` before retrying. |

## Repair reference

The [build-specific source](../scripts/arm64_41428.py) applies two stages in memory. The first adapts the [FineWine ARM64EC fixes](https://github.com/stoicswe/Endfield_FineWine/blob/b6dd6f8473aaece3cfe271f6f672f900447d53e6/patcher-app/Sources/FineWinePatcher/ArmNtdllFix.swift) for bitmap bounds and missing stack-walk entries. The second checks a saved-register address during Wine stack unwinding and returns Wine's existing bad-function-table error if the address exceeds the 47-bit user range. It does not validate every possible memory access. The complete input and both outputs are checked by SHA-256.

| ARM64EC ntdll.dll | SHA-256 |
| --- | --- |
| Original build 41428 | `391bf63aeda97627849edc9df06e53cd569180370d45985f66ceb57668e5f44d` |
| First stage | `135b88020ed9e2d71a5a20827ebd21ec3dd49f5320b50ef1d17c4606d45e126f` |
| Final private library | `3fce802cc5d294c6e76cb5c96d768feb8392f12edee73fddc9c00b7fe405beb2` |

See the [validation record](VALIDATION.md) for test coverage and limits. Keep registry exports, account details, dumps and raw Wine traces private.
