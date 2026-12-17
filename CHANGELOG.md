# Changelog

## 2026-12-17 · CrossOver Preview ARM64

- Repair the observed world-loading freeze in a private Wine runtime for build 27.0.0.41428.
- Add [reinstall, verification and restore commands](docs/REINSTALL.md) for the GRYPHLINK edition with D3DMetal and CrossArch.
- Add an optional ProArt PA279CDV selector and automated tests using synthetic files.
- Keep the original 26.3 display repair separate.

## v0.1.0 — 2026-10-15

Initial public source snapshot recovered from the verified local installation.

- Include the v4 Endfield-only safe-area window and coherent coordinate mapping implementation.
- Preserve Wine compatibility and macOS driver patches with upstream license scope.
- Add standalone library build commands, portable geometry/AppKit tests and CI.
- Document the tested configuration, original-Bottle private runtime integration, migration checks and incomplete clean-runtime reconstruction provenance.

This is a source prerelease, not a complete CrossOver runtime or one-click installer.
