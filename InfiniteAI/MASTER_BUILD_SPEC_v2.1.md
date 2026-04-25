# MASTER BUILD SPECIFICATION — v2.1 (CODEX-READY)
# Portable Agentic Coding Assistant — USB + Docker Edition
# =====================================================================
# Hand this entire document to Codex as the authoritative build spec.
# Build strictly in the order defined in PHASE PLAN.
#
# ALSO PROVIDE TO CODEX ALONGSIDE THIS DOCUMENT:
#   - The full MemPalace README from https://github.com/milla-jovovich/mempalace
#   - The MCP tool reference from https://mempalaceofficial.com/reference/mcp-tools
#
# This v2.1 document supersedes all earlier versions.
# In any conflict, this file wins.
# =====================================================================

---

## 0. PURPOSE OF THIS SPEC

Build a fully self-contained, portable, private coding assistant that ships in two
distribution modes from one codebase:

- **Mode A — USB Drive (primary product)**
- **Mode B — Docker Container (developer/open-source distribution)**

This specification is written to eliminate ambiguity for Codex. Any behavior not
explicitly allowed here should be treated as disallowed until implemented safely.

---

## 1. PRODUCT GOALS

### 1.1 Core Promise

The product must provide:

- fully local inference
- persistent local memory
- portable project workspace
- configurable agent autonomy
- zero system-level dependency installation in USB mode
- safe default behavior
- predictable multi-machine portability

### 1.2 Privacy Promise

No user data leaves the USB or mounted local volumes unless one of the following
is explicitly enabled or triggered by the user:

- web search
- documentation/code search
- optional update checks

There must be:

- no analytics
- no telemetry
- no external logging
- no silent background sync
- no cloud dependency for core functionality

### 1.3 Distribution Modes

#### USB Mode
Runs from a USB drive on Windows, macOS, and Linux. The USB ships with:

- embedded Python runtimes per supported platform
- preloaded models
- bundled binaries
- local memory system
- local UI and tools

No system Python may be required in USB mode.

#### Docker Mode
Developer/open-source mode. A single `docker compose up` must bring up the stack.
Docker mode is the development environment and integration harness for USB mode,
but Docker and USB are not identical operationally.

---

## 2. KEY ARCHITECTURAL DECISIONS

### 2.1 Embedded Python is Mandatory in USB Mode

USB mode must never depend on host-installed Python.

The USB ships with embedded Python runtimes per platform. Launchers and bootstrap
must always use the bundled runtime.

### 2.2 Per-Machine Environments are Mandatory in USB Mode

Each new machine gets its own machine profile and machine-local venv stored on the USB.

### 2.3 Agent Modes are First-Class Product Behavior

The application must support three persistent operating modes:

- `chat`
- `architect`
- `agent`

The active mode must be remembered between sessions and respected by the tool
dispatcher, not just reflected in the UI.

### 2.4 Aider is the Editing/Commit Authority

Aider is the single source of truth for editing flow and commits when edits are allowed.
Do not create a second, competing git workflow unless this spec explicitly says so.

### 2.5 Safe-by-Default Behavior

Default mode is `architect`. File edits and autonomous execution must not happen
unless the active mode permits them.

---

## 3. TECH STACK

| Layer | Technology |
|---|---|
| Inference | llama.cpp (`llama-server`) |
| Models | Qwen2.5-Coder GGUF tiers |
| GPU acceleration | CUDA / Metal / Vulkan |
| Agent editor/runtime | Aider |
| Memory | MemPalace |
| Search | Brave Search API + optional SearXNG |
| MCP | official `mcp` SDK |
| UI | Textual + Rich |
| Local config/runtime | Python 3.10+ embedded runtimes |
| Container | Docker Compose |
| Persistence | USB filesystem or mounted local volumes |

---

## 4. DIRECTORY STRUCTURE

### 4.1 USB Layout

```text
USB_ROOT/
│
├── run.sh
├── run.bat
├── README.txt
│
├── python/
│   ├── win-x64/
│   │   ├── python.exe
│   │   └── ...
│   ├── mac-arm/
│   │   └── bin/python3
│   ├── mac-x86/
│   │   └── bin/python3
│   └── linux-x64/
│       └── bin/python3
│
├── bin/
│   ├── llama-server-linux-cpu
│   ├── llama-server-linux-cuda
│   ├── llama-server-linux-vulkan
│   ├── llama-server-mac-arm
│   ├── llama-server-mac-x86
│   ├── llama-server-win-cpu.exe
│   ├── llama-server-win-cuda.exe
│   └── llama-server-win-vulkan.exe
│
├── models/
│   ├── qwen2.5-coder-32b-q4_k_m.gguf
│   ├── qwen2.5-coder-14b-q4_k_m.gguf
│   ├── qwen2.5-coder-7b-q4_k_m.gguf
│   └── manifest.json
│
├── machines/
│   ├── .machine-secrets/
│   │   └── <seed-hash>.secret
│   └── <machine-id>/
│       ├── profile.json
│       └── venv/
│
├── mempalace/
│   └── palace/
│       ├── bootstrap/
│       └── projects/
│
├── mcp-servers/
│   ├── search/
│   │   └── server.py
│   ├── self/
│   │   └── server.py
│   └── shell/
│       └── server.py
│
├── config/
│   ├── mcp.toml
│   ├── system_prompt.md
│   ├── .aider.conf.yml
│   ├── user_settings.json
│   └── backups/
│
├── workspace/
│   ├── .active_project
│   ├── archive/
│   └── <project-name>/
│
├── logs/
│   ├── launcher.log
│   ├── self_ops.log
│   ├── mcp.log
│   └── session_YYYYMMDD_HHMMSS.txt
│
├── tools/
│   ├── bootstrap.py
│   ├── detect.py
│   ├── runtime.py
│   ├── filesafe.py
│   ├── download_models.py
│   ├── health_check.py
│   ├── updater.py
│   └── ports.py
│
└── ui/
    ├── launcher.py
    ├── onboarding.py
    ├── dashboard.py
    ├── mode_manager.py
    └── assets/
        └── banner.txt
```

### 4.2 Docker Layout

```text
repo/
│
├── docker-compose.yml
├── docker-compose.gpu.yml
├── Dockerfile
├── Dockerfile.cuda
├── .env.example
│
├── scripts/
│   ├── entrypoint.sh
│   └── download_models.sh
│
└── same source tree as USB mode, with these mounted as volumes:
    - models/
    - mempalace/
    - workspace/
    - config/
    - logs/
```

---

## 5. GLOBAL NON-NEGOTIABLE RULES

1. **USB mode may not require host Python.**
2. **Docker mode must skip machine profiles, drive benchmarking, and venv creation.**
3. **All writes to critical config/profile files must be safe atomic writes.**
4. **Mode enforcement must happen in backend tool dispatch, not just UI.**
5. **Aider subprocess must be async and non-blocking.**
6. **llama-server must be launched with an explicit OpenAI-compatible API contract.**
7. **Model load failure must trigger fallback to smaller tiers.**
8. **MemPalace mine must complete before process teardown on exit.**
9. **No silent network behavior except explicitly enabled update checks.**
10. **Top-level failures must show plain-English errors, not raw tracebacks.**

---

## 6. FILE SAFETY AND RECOVERY

### 6.1 Safe Write Requirement

All critical writes must use the same safe write flow:

1. write to `target.tmp`
2. flush
3. fsync
4. atomic rename to target

Applies to:

- `machines/<id>/profile.json`
- `config/user_settings.json`
- `config/mcp.toml`
- `config/.aider.conf.yml` if modified
- corruption recovery outputs
- backups before self-editing operations

Create a shared helper in `tools/filesafe.py`.

### 6.2 Corruption Recovery

If any of these are invalid, unreadable, or partially written:

- `profile.json`
- `user_settings.json`
- `mcp.toml`

then the app must:

1. move the corrupt file to `config/backups/` or adjacent safe backup location
2. add timestamp + `corrupt_` prefix
3. regenerate a valid default
4. notify the user in plain English
5. continue if recovery is possible

---

## 7. EMBEDDED PYTHON RUNTIME RULES

### 7.1 Runtime Resolution

Create `tools/runtime.py` with a function that maps detected OS/arch to bundled runtime:

- Windows x64 → `python/win-x64/python.exe`
- macOS ARM → `python/mac-arm/bin/python3`
- macOS Intel → `python/mac-x86/bin/python3`
- Linux x64 → `python/linux-x64/bin/python3`

If unsupported, show a clear unsupported-platform error and exit.

### 7.2 Venv Creation Rules

#### Windows
- Use bundled `python/win-x64/python.exe`
- Create venv with:
  - `python.exe -m ensurepip --upgrade` if needed
  - `python.exe -m venv <target>`
- Install dependencies into machine-local venv

#### macOS/Linux
- Use bundled `bin/python3`
- Create venv with:
  - `python3 -m ensurepip --upgrade` if needed
  - `python3 -m venv <target>`

### 7.3 USB Runtime Usage

The launcher must always use:

- bundled runtime for bootstrap steps
- machine-local venv Python for app runtime once venv exists

At no point should system Python be required in USB mode.

---

## 8. DETECTION MODULE (`tools/detect.py`)

All detection functions must be pure and return structured data only.

### 8.1 OS and Architecture Detection

Return:

- `os`
- `arch`
- `os_key`

Supported mappings:

- `linux + x86_64 -> linux`
- `darwin + arm64 -> mac-arm`
- `darwin + x86_64 -> mac-x86`
- `windows + amd64/x86_64 -> win`

### 8.2 RAM Detection

Return:

- `total_gb`
- `available_gb`

Use platform-native methods. If detection fails, use safe fallback values and log the fallback.

### 8.3 Model Tier Selection

Allowed tiers:

- `32B`
- `14B`
- `7B`

Default heuristic:

- `available_gb >= 28` → `32B`
- `available_gb >= 12` → `14B`
- else → `7B`

Allow explicit override.

### 8.4 GPU Detection

Return:

- `gpu_type`
- `vram_mb`
- `binary_suffix`
- `n_gpu_layers_auto`

Supported values:

- `nvidia`
- `amd`
- `apple`
- `vulkan`
- `none`

### 8.5 Drive Speed Benchmark

USB mode only.

Write and read a 100MB temp file under `logs/`. Return average MB/s.

Warn once if speed is below 150 MB/s.

### 8.6 Machine Fingerprint

Use stable local host traits plus a generated per-machine install secret.

**Do not use MAC address, network address, or `uuid.getnode()`**

Canonical implementation target:

```python
def get_machine_fingerprint(usb_root: str) -> str:
    """
    Stable machine ID built from:
    - hostname
    - architecture
    - OS
    - a per-machine generated secret persisted on the USB

    The secret is namespaced by a deterministic seed hash so each machine gets
    its own secret file. This avoids a single global secret shared by all machines.
    """
    import os
    import hashlib
    import platform
    import secrets

    host = platform.node().strip() or "unknown-host"
    arch = platform.machine().strip() or "unknown-arch"
    system = platform.system().strip() or "unknown-os"

    seed = f"{host}|{arch}|{system}"
    seed_hash = hashlib.sha256(seed.encode()).hexdigest()[:12]

    secret_dir = os.path.join(usb_root, "machines", ".machine-secrets")
    os.makedirs(secret_dir, exist_ok=True)

    secret_path = os.path.join(secret_dir, f"{seed_hash}.secret")

    if os.path.exists(secret_path):
        with open(secret_path, "r", encoding="utf-8") as f:
            secret = f.read().strip()
    else:
        secret = secrets.token_hex(16)
        tmp_path = secret_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(secret)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, secret_path)

    raw = f"{seed}|{secret}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:10]

    slug = host.lower().replace(" ", "-")[:12] or "machine"

    return f"{slug}-{digest}"
```

---

## 9. MACHINE PROFILE SYSTEM (`tools/bootstrap.py`)

### 9.1 USB Mode Only

Machine profiles exist only in USB mode.

If `MACHINE_ID == "docker"` or launcher is explicitly in Docker mode:

- skip fingerprint generation
- skip profile creation
- skip machine venv creation
- skip drive benchmark
- skip per-machine storage logic

### 9.2 Profile Schema

```json
{
  "machine_id": "macbook-pro-a1b2c3d4",
  "display_name": "Jacob's MacBook Pro",
  "os": "darwin",
  "arch": "arm64",
  "os_key": "mac-arm",
  "ram_total_gb": 36.0,
  "ram_available_gb": 27.0,
  "gpu": {
    "type": "apple",
    "vram_mb": -1,
    "binary_suffix": "",
    "n_gpu_layers_auto": 999,
    "mode": "auto",
    "n_gpu_layers_override": null
  },
  "drive_speed_mbps": 412.0,
  "drive_warned": false,
  "model_tier": "32B",
  "model_override": null,
  "llama_port": 11434,
  "health_ok": true,
  "first_seen": "2026-04-20T10:00:00Z",
  "last_seen": "2026-04-20T10:00:00Z",
  "launch_count": 1
}
```

### 9.3 Existing vs New Machine

If profile exists:

- load it
- update `last_seen`
- increment `launch_count`
- validate key fields
- safe-write the updated profile

If profile does not exist:

- run full bootstrap
- build venv from embedded Python
- write profile
- then continue launch

### 9.4 Bootstrap Flow for New Machines

Terminal-mode bootstrap before TUI:

1. print that a new machine was detected
2. resolve embedded runtime
3. detect OS/arch/RAM/GPU
4. benchmark drive
5. choose model tier
6. create machine-local venv
7. install requirements
8. reserve/select llama port
9. write profile safely
10. print success and continue launch

### 9.5 GPU Layers Resolution

Support GPU modes:

- `auto`
- `full`
- `manual`
- `disabled`

Rules:

- `disabled` → 0
- `full` → 999
- `manual` → use override integer
- `auto` → use computed auto value

### 9.6 Binary Resolution

macOS always uses the non-suffixed platform binary.

Linux/Windows use:

- CPU variant if GPU disabled or unavailable
- platform GPU binary if available and enabled
- CPU fallback if preferred binary missing

---

## 10. MODEL MANIFEST AND LOAD POLICY

### 10.1 `models/manifest.json`

Manifest must include metadata for each shipped model:

```json
[
  {
    "filename": "qwen2.5-coder-32b-q4_k_m.gguf",
    "name": "qwen2.5-coder-32b",
    "tier": "32B",
    "size_gb": 20.0,
    "layers": 64,
    "recommended_ctx": 8192,
    "sha256": "..."
  },
  {
    "filename": "qwen2.5-coder-14b-q4_k_m.gguf",
    "name": "qwen2.5-coder-14b",
    "tier": "14B",
    "size_gb": 9.0,
    "layers": 40,
    "recommended_ctx": 8192,
    "sha256": "..."
  },
  {
    "filename": "qwen2.5-coder-7b-q4_k_m.gguf",
    "name": "qwen2.5-coder-7b",
    "tier": "7B",
    "size_gb": 5.0,
    "layers": 28,
    "recommended_ctx": 8192,
    "sha256": "..."
  }
]
```

### 10.2 GPU Layer Calculation

Use model metadata, not a hardcoded universal guess.

```python
def calc_layers(vram_mb: int, model_layers: int, model_size_gb: float) -> int:
    usable_gb = max(0.0, (vram_mb / 1024.0) - 1.0)
    ratio = min(1.0, usable_gb / model_size_gb)
    return int(model_layers * ratio)
```

### 10.3 Fallback Chain

Launcher must try:

1. preferred tier
2. next smaller tier
3. smallest tier

If the model file is missing, skip to next fallback.

If the model file exists but `llama-server` exits before health is ready:

- mark the tier as failed for that launch
- log the failure
- try the next smaller tier

If all tiers fail:

- show plain-English error
- suggest trying lower tier, CPU mode, or disabling GPU

---

## 11. LLAMA-SERVER CONTRACT

Codex must not guess how the inference server works.

### 11.1 Canonical Launch Command Shape

```bash
llama-server \
  -m <MODEL_PATH> \
  --host 127.0.0.1 \
  --port <PORT> \
  --ctx-size 8192 \
  --n-gpu-layers <RESOLVED_VALUE> \
  --embedding \
  --jinja
```

### 11.2 API Contract

The app assumes these endpoints are available:

- `POST /v1/chat/completions`
- `POST /v1/completions`
- `POST /v1/embeddings`
- `GET /health`

### 11.3 Health Polling

Launcher must poll:

- `http://127.0.0.1:<port>/health`

Max wait:

- 120 seconds

Polling cadence:

- 1 second

### 11.4 Port Management

Default preferred port is `11434`.

If port is unavailable:

- try `11435`, then `11436`, etc.
- choose first free port in a bounded range
- persist selected port in machine profile for USB mode
- pass same resolved port to:
  - llama-server
  - Aider config
  - UI status display

Create shared helper in `tools/ports.py`.

### 11.5 Logging

Every launch must log:

- selected binary
- selected model
- selected port
- GPU mode
- resolved `n_gpu_layers`
- fallback attempts
- final ready success or failure

---

## 12. AIDER CONTRACT AND MODES

### 12.1 Persistent User-Selectable Modes

`config/user_settings.json` must include:

```json
{
  "agent_mode": "architect",
  "auto_update_check": false
}
```

Allowed values for `agent_mode`:

- `chat`
- `architect`
- `agent`

If missing or invalid, default to `architect`.

### 12.2 Mode Meaning

#### Chat Mode
Read-only conversational mode.

Blocked:

- file writes
- shell execution
- git commits
- self-modification tools

#### Architect Mode
Plan-first mode and default operating mode.

Allowed:

- reading files
- planning
- showing diffs
- edits only through confirmation/approved edit flow
- limited shell usage if confirmation is satisfied

#### Agent Mode
Highest autonomy mode.

Allowed:

- file writes
- shell usage
- autonomous edits
- Aider auto-commit flow
- broader tool execution

### 12.3 Hard Enforcement Requirement

Mode enforcement must happen in the tool dispatcher layer.

Before any tool execution, check mode.

Rules:

- `chat` blocks all mutating tools
- `architect` requires confirmation flow for mutating tools
- `agent` allows all permitted tools

It is not acceptable to enforce this only through UI labels or prompts.

### 12.4 Aider Launch Mapping

#### Chat
Launch Aider in a non-mutating, read-oriented configuration.
No auto-commits.

#### Architect
Launch in architect mode.
This is the default.

#### Agent
Launch with the most autonomous allowed configuration.
Auto-commit behavior may be enabled here.

### 12.5 Commit Ownership

Aider is the editing/commit authority when edits are enabled.

Do not create a second independent git commit system unless required for a
specialized fallback. The main path must be Aider-driven.

### 12.6 Async Execution Requirement

Aider must be launched as an `asyncio` subprocess.

Requirements:

- non-blocking
- piped stdin
- piped stdout
- piped stderr
- stream stdout/stderr live into RichLog
- preserve TUI responsiveness
- support session reset without killing llama-server

---

## 13. LAUNCHER SCRIPTS

### 13.1 `run.sh` (Linux/macOS USB)

Execution order:

1. resolve `USB_ROOT`
2. export `USB_ROOT`
3. invoke bundled Python runtime
4. load or create machine profile
5. resolve bundled runtime and machine venv
6. run health validation
7. resolve port
8. resolve binary/model/GPU layers
9. start llama-server
10. poll health
11. load user settings + active mode
12. launch TUI from machine venv Python
13. on exit: mine memory, then stop subprocesses cleanly

### 13.2 `run.bat` (Windows USB)

Mirror the same logic using Windows equivalents.

### 13.3 `entrypoint.sh` (Docker)

Docker mode must:

- skip machine profiles
- skip drive benchmarking
- use environment variables
- use Linux code path
- still obey mode system and inference contract

---

## 14. DOCKER SPEC

### 14.1 docker-compose.yml

Docker mode must mount:

- `models`
- `mempalace`
- `workspace`
- `config`
- `logs`

### 14.2 Docker Separation Rules

If `MACHINE_ID == "docker"`:

- no machine fingerprint
- no machine-local secrets
- no per-machine venv
- no drive benchmark
- no machine profile manager UI actions

Docker uses env vars and mounted persistent volumes only.

---

## 15. MCP SERVERS

All servers use Python 3.10+ and official `mcp` SDK.

### 15.1 Search Server

Primary backend:

- Brave Search API

Optional fallback:

- SearXNG if configured

Requirements:

- async-friendly behavior
- max timeout 10 seconds
- structured error returns
- no UI freeze
- online status checks cached
- status bar shows searching state while active

Tools:

- `web_search(query, num_results=5)`
- `web_fetch_page(url)`
- `search_code(query)`
- `search_docs(query, library_name)`

### 15.2 Self Server

Tools:

- `self_read_config`
- `self_write_config`
- `self_register_server`
- `self_reload_server`
- `self_list_servers`
- `self_edit_system_prompt`
- `self_read_system_prompt`
- `self_install_tool`

Safety requirements:

- backup before every write
- validate TOML before writing
- sanitize tool/package names
- preview mode unless explicitly confirmed where applicable
- log every self operation

### 15.3 Shell Server

Tools:

- `shell_run`
- `shell_run_python`
- `shell_run_node`

Hard requirements:

- enforce cwd inside active project
- reject absolute paths outside allowed workspace
- reject path traversal
- use `subprocess.run(..., shell=False, ...)`
- default timeout 30 seconds
- max output cap 1MB
- clear errors if required runtime missing

The shell server must not rely only on a blacklist.

---

## 16. TUI

### 16.1 General Requirements

- Textual-based
- minimum terminal size 80x24
- show resize prompt if too small
- never crash on undersized terminal
- dark industrial terminal aesthetic

### 16.2 Header

Header must display at least:

- agent name
- current mode
- model tier
- active project
- GPU status

Example:

```text
[AGENT_NAME] · Mode: ARCHITECT · Qwen2.5-Coder 14B · Project: my-app · GPU: ●
```

### 16.3 Main Regions

- memory panel
- agent output panel
- input area
- status bar

### 16.4 Status Bar

Must show:

- model
- GPU type
- RAM
- USB speed if in USB mode
- online/offline state
- selected port

### 16.5 Keyboard Shortcuts

Required shortcuts:

- `Ctrl+N` → new session
- `Ctrl+M` → memory browser
- `Ctrl+T` → tool manager
- `Ctrl+P` → project switcher
- `Ctrl+H` → machine manager
- `Ctrl+G` → GPU settings
- `Ctrl+S` → force save to memory
- `Ctrl+U` → apply update if available
- `Ctrl+Q` → graceful quit
- `Ctrl+?` → help overlay
- `Ctrl+L` → cycle mode (`chat -> architect -> agent`)

### 16.6 Mode Switching

Mode switching must:

- update header immediately
- persist to `user_settings.json`
- show a confirmation toast
- affect backend tool authorization immediately

### 16.7 Memory Browser

Provide:

- wing/hall/room/drawer navigation
- search
- drawer export
- delete with confirmation

### 16.8 Tool Manager

Provide:

- server name
- enabled/disabled state
- tool count
- description
- reload action
- logs view

### 16.9 Project Switcher

Provide:

- list workspace subdirs
- create new project
- archive project
- switch active project
- re-scope memory and tools without model restart

### 16.10 Machine Manager

USB mode only.

Provide:

- known machines
- rename display name
- rebuild env
- delete machine profile
- model override per machine
- GPU mode per machine
- total storage used by `machines/`

If in Docker mode, hide or disable this panel.

---

## 17. ONBOARDING

### 17.1 Global First Run Only

Triggered when `config/user_settings.json` does not exist.

### 17.2 Required Screens

1. welcome
2. user name
3. agent name
4. model tier review + optional override
5. GPU mode review
6. mode explanation + choose default mode
7. optional Brave API key
8. update-check opt-in
9. drive-speed info (USB only)
10. memory bootstrap
11. ready screen

### 17.3 Initial Defaults

If user skips optional settings:

- `agent_mode = architect`
- `auto_update_check = false`

---

## 18. MEMORY LIFECYCLE (MEMPALACE)

### 18.1 Required Integration Points

At launch:

- load active project
- call wake-up behavior for active project memory

At task completion:

- append concise diary/summary

At session reset (`Ctrl+N`):

- mine current session
- reset Aider context
- keep model running

At quit:

1. mine session
2. wait for completion
3. then terminate Aider
4. then terminate llama-server

This order is mandatory.

### 18.2 Bootstrap Memory

On first onboarding:

- create bootstrap wing
- store user name
- store agent name
- store initial date
- optionally mine existing workspace if non-empty

---

## 19. SYSTEM PROMPT

`config/system_prompt.md` must be template-based and replace placeholders at runtime.

Required behavior themes:

- local/private identity
- persistent memory usage
- mode awareness
- project isolation
- safe tool use
- explicit web-search notice before searching
- concise output
- no assumptions about project structure

The prompt must not be the sole enforcement mechanism for safety-critical actions.

---

## 20. HEALTH CHECK (`tools/health_check.py`)

Must validate:

- selected runtime exists
- machine venv exists or can be created
- required packages import
- selected llama binary exists
- at least one GGUF exists
- model manifest is readable
- palace directory writable
- workspace exists
- logs exists
- config is readable or recoverable

Health failures must show numbered plain-English messages.

Never dump raw tracebacks to user-facing output.

---

## 21. UPDATER (`tools/updater.py`)

### 21.1 Opt-In Only

Update checks are disabled by default.

Only check for updates when:

- user enabled `auto_update_check`, or
- user manually requests check/apply action

### 21.2 Update Scope

May update:

- launchers
- UI
- tools
- MCP server code
- system prompt template
- merge-safe MCP config entries

Must never overwrite:

- user memory
- models
- workspace
- machine profiles
- user settings

### 21.3 Timeout

Network timeout must be short and non-blocking.

---

## 22. README ASSET

Provide end-user `README.txt` explaining:

- how to launch on each platform
- what first run does
- privacy promise
- portability
- keyboard shortcuts
- USB speed expectations
- support contact

Do not over-promise exact startup times if they depend on hardware.

---

## 23. IMPLEMENTATION NOTES FOR CODEX

### 23.1 What Codex Must Not Assume

Do not assume:

- host Python exists
- port 11434 is always free
- one machine secret can serve all machines
- UI mode labels are enough for enforcement
- missing model means fatal error without fallback
- Docker should share USB profile logic
- shell blacklist alone is sufficient safety

### 23.2 What Codex Must Implement Explicitly

Codex must implement:

- bundled runtime resolution
- safe-write helper
- per-machine secret scoping
- port probing and persistence
- async Aider subprocess control
- strict mode-based tool authorization
- model load fallback
- ordered exit lifecycle with MemPalace mine first
- Docker/USB behavior separation

---

## 24. QUALITY BAR — SHIP CRITERIA

### Docker
- `docker compose up` launches successfully
- mounted volumes persist state
- GPU override path works when applicable
- Docker skips machine-profile behavior cleanly

### USB Core
- no host Python required
- new machine bootstrap succeeds
- known machine launches without repeating setup
- venv created from embedded runtime
- health checks pass or fail clearly
- port conflict handled automatically
- launcher/TUI use same resolved port

### Model/Inference
- tier selection works by RAM
- GPU layers resolve correctly
- missing or failing model falls back to smaller tier
- llama-server reaches health before UI launch
- Aider connects to actual resolved local API

### Modes
- default to architect if unset
- mode persists across relaunch
- mode switching updates backend enforcement immediately
- chat mode blocks all mutating operations
- architect mode requires approved mutating flow
- agent mode permits full intended autonomy

### Memory
- wake-up happens on launch
- diary/mine occur at intended lifecycle points
- Ctrl+N mines before reset
- Ctrl+Q mines before teardown
- project switch re-scopes memory/tools without model restart

### Safety
- critical files use safe atomic writes
- corrupt config recovers without hard crash when possible
- shell server enforces workspace boundaries
- self-editing creates backups
- updater does not run silently unless enabled

### UX
- TUI renders on supported terminals
- small terminal shows resize prompt
- status bar updates live
- current mode visible at all times
- searching state visible during search activity

---

## 25. V2.2+ ROADMAP (DOCUMENT ONLY — DO NOT BUILD NOW)

- voice input with local STT
- side-by-side diff viewer
- session export to markdown
- multi-agent review mode
- optional desktop GUI shell
- optional plug-in autorun helpers where platform permits

---

## 26. PHASE PLAN FOR CODEX (BUILD ORDER)

Codex must complete one phase at a time. Do not move to the next phase until
the current phase is working and validated according to its exit criteria.

### PHASE 0 — FOUNDATION AND SHARED HELPERS

Build:
- project skeleton
- `tools/filesafe.py`
- `tools/runtime.py`
- `tools/ports.py`
- baseline config loaders
- corruption recovery helpers

Exit criteria:
- safe write helper works
- runtime resolution works on supported path conventions
- port probing works
- corrupted config can be recovered into valid default

### PHASE 1 — DOCKER FIRST BOOTSTRAP

Build:
- Dockerfile
- Docker compose files
- entrypoint
- environment loading
- mounted volume support
- basic llama-server launch contract in Docker mode

Exit criteria:
- `docker compose up` starts
- Docker mode skips machine profile logic
- llama-server launches and `/health` responds
- resolved port reaches Aider-compatible API path

### PHASE 2 — DETECTION + MODEL RESOLUTION

Build:
- `tools/detect.py`
- model manifest parser
- model tier selection
- GPU layer calculation from manifest metadata
- binary resolution

Exit criteria:
- OS/arch/RAM/GPU detection returns structured results
- preferred model tier resolves correctly
- binary selection works
- fallback order is deterministic

### PHASE 3 — USB RUNTIME + MACHINE BOOTSTRAP

Build:
- embedded runtime resolution
- machine fingerprint logic
- per-machine secret storage
- machine profile creation/update
- venv creation from bundled runtime
- dependency install path

Exit criteria:
- no host Python dependency in USB mode
- first machine bootstrap completes
- subsequent launch uses saved profile
- machine secret is namespaced per machine seed
- profile safe-write works

### PHASE 4 — LLAMA LAUNCHER + FALLBACK CONTROL

Build:
- launcher-side server startup
- health polling
- port fallback
- model fallback if server dies before ready
- logging

Exit criteria:
- server launch works in USB and Docker paths
- busy default port triggers alternate port selection
- failed model load falls back cleanly
- logs show selected model/binary/port/layers

### PHASE 5 — AIDER INTEGRATION

Build:
- async Aider subprocess
- stdin/stdout/stderr wiring
- dynamic Aider config based on resolved port
- non-blocking session management

Exit criteria:
- TUI can stream Aider output without freezing
- Aider uses actual local inference endpoint
- session reset can restart Aider flow without killing llama-server

### PHASE 6 — MODE SYSTEM + ENFORCEMENT

Build:
- `chat`, `architect`, `agent` settings
- mode persistence in user settings
- dispatcher-layer tool authorization
- mode switch action

Exit criteria:
- mode persists across relaunch
- chat mode blocks mutating tools
- architect mode enforces approved mutating flow
- agent mode enables intended autonomy
- mode change takes effect immediately

### PHASE 7 — TUI CORE

Build:
- launcher UI
- output panel
- memory panel placeholders
- status bar
- keyboard shortcuts
- resize handling
- mode display

Exit criteria:
- TUI launches in both Docker and USB mode
- layout is responsive enough for 80x24 minimum
- mode, project, model, and GPU are visible
- no blocking behavior during live agent output

### PHASE 8 — MEMORY INTEGRATION

Build:
- launch wake-up
- diary append hooks
- session mine hooks
- quit/reset lifecycle ordering
- bootstrap memory seeding

Exit criteria:
- launch loads memory
- Ctrl+N mines before reset
- Ctrl+Q mines before teardown
- bootstrap memory exists after onboarding

### PHASE 9 — MCP SERVERS

Build:
- search server
- self server
- shell server
- structured logs
- server registry integration

Exit criteria:
- search returns structured results or structured timeout error
- self server writes backups before edits
- shell server respects workspace boundaries and timeout rules
- MCP registry loads and tools are callable

### PHASE 10 — ONBOARDING + SETTINGS UX

Build:
- onboarding wizard
- user settings creation
- mode selection
- Brave key input
- update-check opt-in
- GPU/mode/model review

Exit criteria:
- first-run wizard completes cleanly
- `user_settings.json` is valid
- defaults populate correctly if user skips optional steps
- onboarding does not rerun unnecessarily

### PHASE 11 — PROJECT/MACHINE MANAGEMENT UI

Build:
- project switcher
- machine manager
- GPU settings view
- tool manager
- memory browser

Exit criteria:
- project switch updates active project and re-scopes memory/tools
- machine manager only appears in USB mode
- rebuild/delete machine actions work
- GPU settings persist to profile

### PHASE 12 — HEALTH CHECK, UPDATER, README, POLISH

Build:
- health-check tool
- updater
- README asset
- final error messaging
- final logging polish

Exit criteria:
- health check passes/fails clearly
- updater only runs when enabled/requested
- README is present and accurate
- user-facing failures are plain-English

### PHASE 13 — FINAL INTEGRATION TEST PASS

Run end-to-end validation for:
- Docker clean boot
- USB first machine boot
- USB repeat launch
- port conflict
- model fallback
- mode enforcement
- memory lifecycle
- corrupt config recovery
- search timeout handling
- graceful shutdown order

Exit criteria:
- all critical path tests pass
- no known contradiction remains
- no silent dependency on host Python exists
- no phase-specific shortcuts remain in production path

---

## 27. FINAL BUILD RULE FOR CODEX

Before starting each new phase, verify the previous phase exit criteria.
Do not continue on the assumption that earlier work is correct.
Each phase must be operational before the next phase begins.

If a phase reveals a contradiction in implementation, fix the contradiction in
the code and align with this spec before proceeding.

---

END OF MASTER BUILD SPECIFICATION — v2.1
