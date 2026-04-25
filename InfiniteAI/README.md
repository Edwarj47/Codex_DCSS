# InfiniteAI

Engineering handoff README for the local repo copy.

## Current state

InfiniteAI was built and validated on the VPS through the core product phases and then extended with:

- cross-platform bundled runtimes for:
  - Linux x64
  - macOS Apple Silicon
  - macOS Intel
  - Windows x64
- cross-platform llama runtime asset selection
- commercial packaging scaffolding
- personal portable license agreement for **Data Centric Software Solutions LLC**
- Windows-first launcher packaging path

## Repo documents

- End-user overview: `README.txt`
- Transfer/startup guide: `README_Instructions.md`
- License terms: `LICENSE_AGREEMENT.md`
- Release notes/build flow: `release/BUILDING.md`
- Release metadata: `release/release_metadata.json`

## Validated on VPS

Validated live on this Linux VPS:

- portable Linux runtime path
- Docker path
- health check
- launcher flow
- test suite

Latest full suite result on VPS:

- `70 tests passed`

Linux container status at last validation:

- `infiniteai-infiniteai-1` healthy
- internal llama `/health` returned `{"status":"ok"}`

## Important constraint

The Windows and macOS packaging/runtime paths were prepared and tested at the path/logic level, but they were **not** executed natively on this Linux VPS.

That means local validation should focus on:

- Windows launcher build and run
- macOS runtime and launcher behavior
- release archive sanity on real host OSes

## GitHub source repo scope

The GitHub repo should track source code, docs, tests, config templates, release tooling, and manifests.

It should not track generated portable payloads or local user state, including:

- bundled Python runtimes under `python/`
- extracted llama.cpp binaries under `bin/`
- downloaded archives under `downloads/`
- local GGUF model files under `models/`
- machine profiles, memory stores, logs, and workspace histories

Use `python -m tools.assets --platform <target>` or `--all-platforms` to rebuild runtime assets before local portable testing or release packaging.

## Commercial packaging status

Implemented:

- `LICENSE_AGREEMENT.md`
- `branding/README.md`
- `release/release_metadata.json`
- `release/BUILDING.md`
- `release/windows/launcher_main.py`
- `release/windows/InfiniteAI.spec`
- `release/windows/build_windows_launcher.ps1`
- `tools/release_builder.py`

Current release-builder targets:

- `windows-x64`
- `linux-x64`

## Recommended next steps on local machine

1. Run the full test suite again locally.
2. Validate Linux portable startup if testing on Linux.
3. On Windows:
   - build `InfiniteAI.exe` from `release/windows/`
   - run it against the bundled repo layout
   - verify bootstrap + launcher startup
4. Add branding assets once available:
   - `branding/icon.ico`
   - `branding/icon.icns`
5. Build first real release archive(s).
6. Configure git remote and push first commit batch.

## Git status note

At handoff time, the repo contains substantial uncommitted work after the snapshot commit, including:

- cross-platform runtime assets
- release packaging scaffolding
- updated docs
- new tests

Review `git status` before the first commit to GitHub.
