from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from tools.mcp_logging import log_mcp_event
from tools.config import read_user_settings_if_exists


SEARCH_TIMEOUT_SECONDS = 10


def get_server_tools(root: Path) -> dict[str, Any]:
    return {
        "web_search": lambda **kwargs: web_search(root, **kwargs),
        "web_fetch_page": lambda **kwargs: web_fetch_page(root, **kwargs),
        "search_code": lambda **kwargs: search_code(root, **kwargs),
        "search_docs": lambda **kwargs: search_docs(root, **kwargs),
    }


def web_search(root: Path, query: str, num_results: int = 5) -> dict[str, Any]:
    try:
        results = _perform_web_search(query=query, num_results=num_results)
        payload = {"query": query, "count": len(results)}
        log_mcp_event(root, "search", "web_search", "ok", payload)
        return {"ok": True, "query": query, "results": results}
    except TimeoutError as exc:
        payload = {"query": query, "error": str(exc), "timeout_seconds": SEARCH_TIMEOUT_SECONDS}
        log_mcp_event(root, "search", "web_search", "timeout", payload)
        return {"ok": False, "error_type": "timeout", "error": str(exc), "query": query}
    except Exception as exc:  # pragma: no cover - network variability
        payload = {"query": query, "error": str(exc)}
        log_mcp_event(root, "search", "web_search", "error", payload)
        return {"ok": False, "error_type": "error", "error": str(exc), "query": query}


def web_fetch_page(root: Path, url: str) -> dict[str, Any]:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "InfiniteAI/1.0"})
        with urllib.request.urlopen(request, timeout=SEARCH_TIMEOUT_SECONDS) as response:
            body = response.read(20000).decode("utf-8", "replace")
        log_mcp_event(root, "search", "web_fetch_page", "ok", {"url": url})
        return {"ok": True, "url": url, "content": body}
    except TimeoutError as exc:
        log_mcp_event(root, "search", "web_fetch_page", "timeout", {"url": url, "error": str(exc)})
        return {"ok": False, "error_type": "timeout", "error": str(exc), "url": url}
    except Exception as exc:  # pragma: no cover - network variability
        log_mcp_event(root, "search", "web_fetch_page", "error", {"url": url, "error": str(exc)})
        return {"ok": False, "error_type": "error", "error": str(exc), "url": url}


def search_code(root: Path, query: str) -> dict[str, Any]:
    project_dir = _active_project_dir(root)
    cmd = ["rg", "-n", "--no-heading", query, str(project_dir)]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=SEARCH_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError:
        return {"ok": False, "error_type": "missing_runtime", "error": "ripgrep (rg) is required for search_code"}
    except subprocess.TimeoutExpired as exc:
        log_mcp_event(root, "search", "search_code", "timeout", {"query": query, "error": str(exc)})
        return {"ok": False, "error_type": "timeout", "error": str(exc), "query": query}

    matches = []
    for line in result.stdout.splitlines()[:50]:
        parts = line.split(":", 2)
        if len(parts) == 3:
            matches.append({"path": parts[0], "line": int(parts[1]), "text": parts[2]})
    log_mcp_event(root, "search", "search_code", "ok", {"query": query, "count": len(matches)})
    return {"ok": True, "query": query, "cwd": str(project_dir), "results": matches}


def search_docs(root: Path, query: str, library_name: str) -> dict[str, Any]:
    full_query = f"{library_name} {query} documentation"
    result = web_search(root, full_query, num_results=5)
    result["library_name"] = library_name
    return result


def _perform_web_search(query: str, num_results: int) -> list[dict[str, str]]:
    brave_key = os.environ.get("BRAVE_SEARCH_API_KEY", "").strip()
    if not brave_key:
        settings = read_user_settings_if_exists(Path.cwd())
        if settings:
            brave_key = str(settings.get("brave_search_api_key", "")).strip()
    if not brave_key:
        raise RuntimeError("Brave Search API key is not configured.")
    url = "https://api.search.brave.com/res/v1/web/search?" + urllib.parse.urlencode(
        {"q": query, "count": max(1, min(num_results, 20))}
    )
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "InfiniteAI/1.0",
            "X-Subscription-Token": brave_key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=SEARCH_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        if isinstance(getattr(exc, "reason", None), TimeoutError):
            raise TimeoutError("Web search timed out.") from exc
        raise RuntimeError(f"Web search failed: {exc}") from exc

    results = payload.get("web", {}).get("results", [])
    return [
        {
            "title": str(item.get("title", "")),
            "url": str(item.get("url", "")),
            "description": str(item.get("description", "")),
        }
        for item in results[:num_results]
    ]


def _active_project_dir(root: Path) -> Path:
    active_project = (root / "workspace" / ".active_project").read_text(encoding="utf-8").strip() or "default"
    project_dir = root / "workspace" / active_project
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir
