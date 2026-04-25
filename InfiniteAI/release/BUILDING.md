# Release Packaging Notes

This folder contains the commercial release scaffolding for InfiniteAI.

## Current state

- The product core remains the portable repo bundle.
- Windows-first packaging is scaffolded here.
- The Windows launcher source and PyInstaller spec are included.
- A Linux VPS can prepare release folders and archives.
- A production Windows `.exe` must be built and signed on a Windows machine.

## Windows build flow

1. On a Windows x64 machine, clone or copy the InfiniteAI bundle.
2. Create a build venv and install PyInstaller.
3. Build the launcher from:
   - `release/windows/launcher_main.py`
   - `release/windows/InfiniteAI.spec`
4. Sign the produced `InfiniteAI.exe`.
5. Run the release builder:
   - `python -m tools.release_builder --target windows-x64`

## Branding

Before signing and public release, add approved branding files under `branding/`.

Expected future assets:

- `branding/icon.ico`
- `branding/icon.icns`

## Signing

- Windows: Authenticode-sign `InfiniteAI.exe`
- macOS: sign and notarize `InfiniteAI.app`
- Linux: publish SHA256 checksums and optionally a GPG-signed checksum file

## Release archives

Generated archives are written to:

- `release/dist/`

Staging folders are written to:

- `release/build/`
