# InfiniteAI Transfer and Startup Instructions

This document covers two ways to move InfiniteAI off this VPS:

1. Copy the project to a USB drive and run it as a portable local bundle.
2. Export the Docker image and project files from this VPS, move them to your PC, and run the container there.

The local bundle now includes platform-specific runtimes and llama binaries for:

- Linux x64
- macOS Apple Silicon
- macOS Intel
- Windows x64

Commercial release notes:

- license terms live in `LICENSE_AGREEMENT.md`
- release metadata lives in `release/release_metadata.json`
- Windows launcher packaging is scaffolded under `release/windows/`

The paths below assume the project currently lives at:

- `/home/codexvps/Desktop/projects/InfiniteAI`

## 1. USB Method

### What to copy

Copy the entire `InfiniteAI` directory, including:

- `models/`
- `bin/`
- `python/`
- `config/`
- `mempalace/`
- `workspace/`
- `machines/` if you want to preserve machine history from this VPS

If you want a cleaner portable bundle for a new machine, you may remove:

- `logs/*.log`
- `machines/` except `.machine-secrets/` if you do not want old machine profiles
- `workspace/.aider.*history*`

Do not remove:

- `models/qwen2.5-coder-7b-q4_k_m.gguf`
- `bin/llama-server-linux-cpu`
- `bin/llama-server-mac-arm`
- `bin/llama-server-mac-x86`
- `bin/llama-b8855-win-x64/llama-server.exe`
- `python/linux-x64/bin/python3`
- `python/mac-arm/bin/python3`
- `python/mac-x86/bin/python3`
- `python/win-x64/python.exe`

### Copy to USB from this VPS

Attach the USB drive and identify its mount point, then copy the project:

```bash
lsblk -f
rsync -a --info=progress2 /home/codexvps/Desktop/projects/InfiniteAI/ /media/USB/InfiniteAI/
sync
```

Replace `/media/USB/InfiniteAI/` with the actual mounted path.

### First startup from USB on another machine

Pick the runtime that matches the destination OS:

- Linux x64: `python/linux-x64/bin/python3`
- macOS Apple Silicon: `python/mac-arm/bin/python3`
- macOS Intel: `python/mac-x86/bin/python3`
- Windows x64: `python\\win-x64\\python.exe`

#### Linux x64

From the USB copy:

```bash
cd /path/to/USB/InfiniteAI
python/linux-x64/bin/python3 -m tools.bootstrap --root .
python/linux-x64/bin/python3 -m tools.health_check
python/linux-x64/bin/python3 -m ui.launcher
```

#### macOS Apple Silicon

```bash
cd /Volumes/USB/InfiniteAI
python/mac-arm/bin/python3 -m tools.bootstrap --root .
python/mac-arm/bin/python3 -m tools.health_check
python/mac-arm/bin/python3 -m ui.launcher
```

#### macOS Intel

```bash
cd /Volumes/USB/InfiniteAI
python/mac-x86/bin/python3 -m tools.bootstrap --root .
python/mac-x86/bin/python3 -m tools.health_check
python/mac-x86/bin/python3 -m ui.launcher
```

#### Windows x64

```bat
cd /d E:\InfiniteAI
python\win-x64\python.exe -m tools.bootstrap --root .
python\win-x64\python.exe -m tools.health_check
python\win-x64\python.exe -m ui.launcher
```

What happens:

- `bootstrap` creates or refreshes a machine profile under `machines/`
- `health_check` confirms runtime, models, config, and writable directories
- `ui.launcher` starts the TUI

### Repeat startup from USB

After the first run:

Linux:

```bash
cd /path/to/USB/InfiniteAI
python/linux-x64/bin/python3 -m tools.health_check
python/linux-x64/bin/python3 -m ui.launcher
```

macOS Apple Silicon:

```bash
cd /Volumes/USB/InfiniteAI
python/mac-arm/bin/python3 -m tools.health_check
python/mac-arm/bin/python3 -m ui.launcher
```

macOS Intel:

```bash
cd /Volumes/USB/InfiniteAI
python/mac-x86/bin/python3 -m tools.health_check
python/mac-x86/bin/python3 -m ui.launcher
```

Windows x64:

```bat
cd /d E:\InfiniteAI
python\win-x64\python.exe -m tools.health_check
python\win-x64\python.exe -m ui.launcher
```

### USB notes

- The USB path is the better option if you want the embedded Python runtime and local files to travel together.
- On first launch on a new machine, InfiniteAI will create a new machine profile in `machines/`.
- If a copied bundle is missing a platform runtime or binary, use any available host Python 3 to repair it:

```bash
python3 -m tools.assets --platform mac-arm
python3 -m tools.assets --platform mac-x86
python3 -m tools.assets --platform win-x64
```

## 2. Docker Method

There are two assets to move:

1. The Docker image
2. The project directory, because the container uses mounted repo folders for models, memory, config, logs, and workspace

### Export the Docker image on this VPS

Save the current image to a tarball:

```bash
docker image inspect infiniteai:dev >/dev/null
docker save infiniteai:dev -o /home/codexvps/Desktop/projects/InfiniteAI/infiniteai-dev-image.tar
```

Optional compression:

```bash
gzip -f /home/codexvps/Desktop/projects/InfiniteAI/infiniteai-dev-image.tar
```

### Copy project files and image to your PC

You can use `scp`, `rsync`, or a mounted drive.

Example with `scp` from your PC:

```bash
scp -r codexvps@YOUR_VPS_IP:/home/codexvps/Desktop/projects/InfiniteAI /path/on/your/pc/
```

If you created the compressed image tarball, it will be included in that directory.

### Load the image on your PC

If uncompressed:

```bash
docker load -i /path/to/InfiniteAI/infiniteai-dev-image.tar
```

If compressed:

```bash
gunzip -c /path/to/InfiniteAI/infiniteai-dev-image.tar.gz | docker load
```

### Startup on your PC with Docker

From the copied project directory:

```bash
cd /path/to/InfiniteAI
docker compose up -d
docker compose ps
docker exec infiniteai-infiniteai-1 python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:11434/health', timeout=5).read().decode())"
```

Expected result:

- the container becomes `healthy`
- the internal health endpoint returns:

```json
{"status":"ok"}
```

### Stop Docker startup on your PC

```bash
cd /path/to/InfiniteAI
docker compose down
```

### Docker notes

- The container depends on the project directory volumes. Do not move only the image and expect the full system state to exist.
- The model is not baked into the image. It remains in `models/` on disk and is mounted into the container.
- If you want a fresh install state, clear or replace:
  - `workspace/`
  - `mempalace/`
  - `logs/`
  - `machines/`

## 3. Which method to use

Use USB if:

- you want a portable local bundle
- you want to avoid Docker on the destination machine
- you want the embedded Python runtime path

Use Docker if:

- your PC already uses Docker comfortably
- you want the same containerized startup path used on this VPS
- you want to keep host dependencies minimal

## 4. Recommended transfer checklist

Before copying from this VPS:

```bash
cd /home/codexvps/Desktop/projects/InfiniteAI
machines/srv1360614-d98eefd3ee/venv/bin/python -m tools.health_check
docker compose ps
```

For USB:

```bash
rsync -a --info=progress2 /home/codexvps/Desktop/projects/InfiniteAI/ /media/USB/InfiniteAI/
sync
```

For Docker:

```bash
docker save infiniteai:dev -o /home/codexvps/Desktop/projects/InfiniteAI/infiniteai-dev-image.tar
```

Then on the destination machine:

- USB path:
  - Linux x64:
    - `python/linux-x64/bin/python3 -m tools.bootstrap --root .`
    - `python/linux-x64/bin/python3 -m tools.health_check`
    - `python/linux-x64/bin/python3 -m ui.launcher`
  - macOS Apple Silicon:
    - `python/mac-arm/bin/python3 -m tools.bootstrap --root .`
    - `python/mac-arm/bin/python3 -m tools.health_check`
    - `python/mac-arm/bin/python3 -m ui.launcher`
  - macOS Intel:
    - `python/mac-x86/bin/python3 -m tools.bootstrap --root .`
    - `python/mac-x86/bin/python3 -m tools.health_check`
    - `python/mac-x86/bin/python3 -m ui.launcher`
  - Windows x64:
    - `python\\win-x64\\python.exe -m tools.bootstrap --root .`
    - `python\\win-x64\\python.exe -m tools.health_check`
    - `python\\win-x64\\python.exe -m ui.launcher`

- Docker path:
  - run `docker load -i infiniteai-dev-image.tar`
  - run `docker compose up -d`
  - confirm `docker compose ps` shows `healthy`

## 5. Current image reference

At the time this document was written, the project container was validated on image:

- `sha256:cd57822daad6023053432c003267157691d8d8ea2b4e757f002533235c4f995c`
