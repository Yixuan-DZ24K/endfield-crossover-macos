# Endfield CrossOver macOS compatibility

**[Reinstall guide for CrossOver Preview ARM64 and D3DMetal](docs/REINSTALL.md)**

This repository contains two separate fixes for Arknights: Endfield on Apple Silicon. Choose the row that matches your CrossOver build.

| Installation | Problem and fix |
| --- | --- |
| **Preview 27.0.0.41428 · ARM64 · D3DMetal** | [Repair world loading after sign-in](docs/REINSTALL.md). Includes a local installer, verification, rollback and optional ASUS ProArt PA279CDV selection. |
| **26.3.0.39832 · x86_64 · DXMT** | [Build the original notch and fullscreen pointer fix](docs/BUILDING.md). Requires a compatible Wine driver and [manual integration](docs/INTEGRATION.md). |

## ARM64 world-loading repair

The December 17 repair was tested on an M5 Pro running macOS 27.3 with DirectX 11, CrossArch, MSync and MetalFX. The game passed the previous loading freeze and reached the in-game menus on the PA279CDV at 3840 × 2160. [Validation and limits](docs/VALIDATION.md)

Start with a dedicated Windows 11 ARM64 bottle containing GRYPHLINK and the installed game. Quit the bottle, set the path, and follow the [prerequisites and installation steps](docs/REINSTALL.md). The optional `--proart` profile requires High Resolution Mode, Clang and MinGW-w64. Omit the flag on both commands to keep normal monitor selection.

```sh
BOTTLE="$HOME/Library/Application Support/CrossOver/Bottles/Arknights Endfield"
python3 scripts/endfield.py check "$BOTTLE" --proart
# Only after the check reports Ready
python3 scripts/endfield.py install "$BOTTLE" --proart
python3 scripts/endfield.py verify "$BOTTLE"
```

Use **Launch with DirectX 11** in GRYPHLINK. The script checks the exact build and hashes, makes a private runtime from your own CrossOver app and backs up the bottle settings. Use `python3 scripts/endfield.py restore "$BOTTLE"` to restore a script-managed installation.

## Earlier CrossOver 26.3 display repair

On October 15, 2026, the user confirmed normal resolution/fullscreen switching, notch avoidance, black top-strip behavior, and pointer clicks with the following configuration:

| Component | Tested configuration |
| --- | --- |
| Mac | Apple M5 Pro, 24 GB unified memory |
| macOS | 27.0.1, build 26A434 |
| CrossOver | 26.3, build 26.3.0.39832 |
| Game / launcher | Endfield 1.6.3 / GRYPHLINK 1.6.0 |
| Graphics backend | DXMT 0.74, DirectX 11 |
| Runtime options | MSync and Retina enabled |
| Display | 3024×1964; top safe-area inset of 32 points / 64 pixels |

The **26.3 display repair** is a source snapshot recovered from the maintenance archive of the verified installation. It includes all surviving repair sources and patches. The original full build directory was removed during cleanup, and a complete rebuild of the runtime from a fresh CrossOver source checkout has not been revalidated. The ARM64 installer does not install this 26.3 display repair. Verification covers the reported checks on this configuration; other hardware, versions, and all gameplay scenarios have not been established.

## Repository contents

- `src/EndfieldNotch.m`: game-only Cocoa window handling, view scaling, an inert black top strip, and coordinate bridging.
- `src/loader.c`: a C bootstrap loaded at native Wine process startup that defers AppKit compatibility loading to the main thread.
- `src/geometry.h`: safe-area geometry and forward/inverse coordinate transforms.
- `src/endfield_coords.h`: the optional coordinate bridge interface used by the Wine driver.
- `patches/`: preserved Wine compatibility, driver coordinate, and historical safe-area metadata patches. Read the patch directory's documentation before applying them.
- `scripts/endfield.py` and `scripts/arm64_41428.py` implement the ARM64 setup and build-specific library repair.
- `src/arm64/` contains the GRYPHLINK launcher and optional ProArt helpers.
- `tests/` contains synthetic ARM64 installer tests and offscreen display tests.
- `docs/`: architecture, integration, validation scope, and source provenance.

## Build and test the sources

Requires macOS, Xcode Command Line Tools, and Python 3. The original display libraries target the x86_64 architecture used by Rosetta.

```sh
python3 tests/test_arm64.py
./scripts/build.sh
./scripts/test.sh
# On Apple Silicon, also test x86_64 after installing Rosetta:
./scripts/test.sh --arch x86_64
python3 scripts/check-publication.py
```

Build products are written to `build/`. These commands do not install anything into a running game or Bottle. The 26.3 display repair requires a matching `winemac.so` with this repository's coordinate bridge patch; copying only the two new libraries is insufficient. Read [BUILDING.md](docs/BUILDING.md) and [INTEGRATION.md](docs/INTEGRATION.md) before integration.

## How the 26.3 display fix works

The tested display has a native resolution of 3024×1964, while the visible area below the notch is 3024×1900. Reporting that smaller Cocoa window directly as the game's client area can leave the image and pointer coordinates inconsistent when the game still renders at the full height. The mismatch is most noticeable on controls near the bottom of the screen.

The v4 implementation preserves the Win32 logical rectangle requested by the game and scales the root view into the native safe area. Mouse events and position queries share the physical-to-logical transform; cursor warps and clipping use its inverse. Windowed mode returns to identity mapping.

While Endfield is active and fullscreen, a nonactivating black panel covers the top inset, and AppKit presentation options hide and disable the menu bar and Dock. Switching applications restores normal presentation. Cmd+Tab remains available.

## License and credits

The original standalone display sources, tools and documentation use the [MIT license](LICENSE). The ARM64 installer, build-specific repair and their Python tests use [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). Wine-derived patches retain **LGPL-2.1-or-later**. DXMT retains its upstream LGPL terms. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the component boundaries and attribution.

The compatibility foundation comes from [Endfield_FineWine](https://github.com/stoicswe/Endfield_FineWine), Wine, CodeWeavers, and dw-proton. Initial installation and troubleshooting referenced [rvacu/Endfield-CrossOver-Patcher](https://github.com/rvacu/Endfield-CrossOver-Patcher), and the resolution/fullscreen white-window recovery used [DXMT 0.74](https://github.com/3Shain/dxmt/releases/tag/v0.74). This repository is an independent source publication and is not an official release of those projects.

CrossOver, game, anti-cheat, and Apple proprietary binaries, Bottle registries, account data, and local troubleshooting logs are not distributed.
