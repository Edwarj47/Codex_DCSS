InfiniteAI Portable Agentic Coding Assistant

Distributed by Data Centric Software Solutions LLC.

What this is
- A local-first coding assistant bundle designed to run from this directory.
- Model execution, memory, configuration, and workspace state stay inside this project tree.

How to launch
- Docker on Linux:
  - `docker compose up -d`
  - The project container starts `llama-server` and keeps state in the mounted repo folders.
- USB / local runtime:
  - Linux: `python/linux-x64/bin/python3 -m tools.bootstrap --root .`
  - macOS Apple Silicon: `python/mac-arm/bin/python3 -m tools.bootstrap --root .`
  - macOS Intel: `python/mac-x86/bin/python3 -m tools.bootstrap --root .`
  - Windows x64: `python\\win-x64\\python.exe -m tools.bootstrap --root .`
  - Then run `-m tools.health_check` and `-m ui.launcher` with the same runtime path.
- Asset repair or fresh platform prep:
  - Run `python3 -m tools.assets --platform <linux-x64|mac-arm|mac-x86|win-x64>`
  - Or `python3 -m tools.assets --all-platforms` to bundle every supported runtime and llama binary into this tree.

What first run does
- Creates `config/user_settings.json` if it does not exist.
- Collects user name, agent name, default mode, optional Brave Search key, and update-check preference.
- Seeds bootstrap memory under `mempalace/`.
- Keeps existing installs out of onboarding once `user_settings.json` already exists.

Privacy promise
- Core coding, memory, and model execution are local.
- Search and updater traffic are opt-in.
- Update checks do not run unless you request them or enable them in settings.

Commercial packaging
- License terms are in `LICENSE_AGREEMENT.md`
- Release metadata and packaging scaffolding are in `release/`
- Windows-first packaging uses a native launcher build path described in `release/BUILDING.md`

Portability
- Models live in `models/`
- Memory lives in `mempalace/`
- Workspace lives in `workspace/`
- Machine-specific state lives in `machines/`
- Bundled runtimes live in `python/linux-x64`, `python/mac-arm`, `python/mac-x86`, and `python/win-x64`
- Bundled llama binaries live in `bin/` with platform-specific paths selected automatically from the current machine
- The updater is restricted to launcher, UI, tools, MCP server code, and merge-safe config paths

Keyboard shortcuts
- `Ctrl+N` new session
- `Ctrl+M` memory browser
- `Ctrl+T` tool manager
- `Ctrl+P` project switcher
- `Ctrl+H` machine manager
- `Ctrl+G` GPU settings
- `Ctrl+S` save memory
- `Ctrl+U` apply update
- `Ctrl+L` cycle mode
- `Ctrl+Q` graceful quit
- `Ctrl+?` help

Health check
- Run `python -m tools.health_check`
- Failures are reported as numbered plain-English messages

Notes
- `chat` mode blocks mutating actions
- `architect` mode requires confirmation for mutating actions
- `agent` mode allows full intended automation
