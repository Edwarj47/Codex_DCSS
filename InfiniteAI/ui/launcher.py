from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.widgets import Footer, Header, Input, RichLog, Static

from tools.config import read_user_settings_if_exists
from tools.launcher_state import LauncherState, cycle_launcher_mode, load_launcher_state
from tools.machine_manager import list_machines, rename_machine, set_machine_gpu_mode, total_machine_storage
from tools.memory_browser import delete_drawer, export_drawer, list_drawers, search_drawers
from tools.memory import MemoryEntry, MemoryManager
from tools.onboarding import OnboardingAnswers, build_onboarding_context, complete_onboarding, onboarding_required
from tools.project_manager import archive_project, create_project, list_projects, switch_project
from tools.session_lifecycle import SessionLifecycle
from tools.tool_manager import get_tool_logs, list_tool_servers
from tools.updater import apply_updates, check_for_updates


HELP_TEXT = """Ctrl+N  New Session
Ctrl+M  Memory Browser
Ctrl+T  Tool Manager
Ctrl+P  Project Switcher
Ctrl+H  Machine Manager
Ctrl+G  GPU Settings
Ctrl+S  Save Memory
Ctrl+U  Apply Update
Ctrl+L  Cycle Mode
Ctrl+Q  Quit
Ctrl+?  Help
"""


class HelpScreen(ModalScreen[None]):
    def compose(self) -> ComposeResult:
        yield Container(Static(HELP_TEXT, id="help-text"), id="help-modal")

    def on_key(self, _event) -> None:
        self.dismiss(None)


class OnboardingScreen(ModalScreen[dict[str, str] | None]):
    CSS = """
    #onboarding-modal {
        width: 92;
        height: 28;
        border: solid #5a6168;
        background: #15191c;
        padding: 1 2;
        margin: 2 4;
    }
    .onboarding-label {
        height: auto;
        color: #c3c9ce;
    }
    .onboarding-input {
        margin: 0 0 1 0;
    }
    """

    def __init__(self, context: dict[str, str]) -> None:
        super().__init__()
        self.context = context

    def compose(self) -> ComposeResult:
        review = (
            f"Model review: {self.context['model_tier']}\n"
            f"GPU review: {self.context['gpu_mode']} ({self.context['gpu_type']})\n"
            f"Drive speed: {self.context['drive_speed']}\n"
            "Defaults if skipped: mode=architect, update checks=off"
        )
        with Container(id="onboarding-modal"):
            yield Static("Onboarding", classes="onboarding-label")
            yield Static(review, id="onboarding-review", classes="onboarding-label")
            yield Static("User name", classes="onboarding-label")
            yield Input(id="onboarding-user", classes="onboarding-input", placeholder="User name")
            yield Static("Agent name", classes="onboarding-label")
            yield Input(id="onboarding-agent", classes="onboarding-input", value="InfiniteAI")
            yield Static("Default mode (chat/architect/agent)", classes="onboarding-label")
            yield Input(id="onboarding-mode", classes="onboarding-input", value="architect")
            yield Static("Brave API key (optional)", classes="onboarding-label")
            yield Input(id="onboarding-brave", classes="onboarding-input", password=True)
            yield Static("Auto update check (true/false)", classes="onboarding-label")
            yield Input(id="onboarding-update", classes="onboarding-input", value="false")

    def collect(self) -> dict[str, str]:
        return {
            "user_name": self.query_one("#onboarding-user", Input).value,
            "agent_name": self.query_one("#onboarding-agent", Input).value,
            "agent_mode": self.query_one("#onboarding-mode", Input).value,
            "brave_search_api_key": self.query_one("#onboarding-brave", Input).value,
            "auto_update_check": self.query_one("#onboarding-update", Input).value,
        }


class InfiniteAILauncher(App):
    CSS = """
    Screen {
        background: #101214;
        color: #d7dadc;
    }
    #shell {
        layout: vertical;
        height: 1fr;
    }
    #resize-warning {
        background: #2a1d1d;
        color: #ffcf99;
        padding: 1 2;
        border: solid #6d4d4d;
        content-align: center middle;
        height: 1fr;
    }
    #main-grid {
        height: 1fr;
    }
    .panel {
        border: solid #3b4147;
        padding: 0 1;
        margin: 0 1 1 1;
        background: #161a1d;
    }
    #top-panels {
        height: 1fr;
    }
    #memory-panel, #output-panel {
        width: 1fr;
    }
    #input-panel {
        height: 7;
    }
    #status-bar {
        dock: bottom;
        height: 1;
        background: #1f252a;
        color: #c3c9ce;
        padding: 0 1;
    }
    #help-modal {
        width: 42;
        height: 14;
        border: solid #5a6168;
        background: #15191c;
        padding: 1 2;
        margin: 4 8;
    }
    #help-text {
        content-align: left middle;
    }
    """

    BINDINGS = [
        Binding("ctrl+n", "new_session", "New Session"),
        Binding("ctrl+m", "memory_browser", "Memory Browser"),
        Binding("ctrl+t", "tool_manager", "Tool Manager"),
        Binding("ctrl+p", "project_switcher", "Project Switcher"),
        Binding("ctrl+h", "machine_manager", "Machine Manager"),
        Binding("ctrl+g", "gpu_settings", "GPU Settings"),
        Binding("ctrl+s", "save_memory", "Save Memory"),
        Binding("ctrl+u", "apply_update", "Apply Update"),
        Binding("ctrl+q", "quit", "Quit"),
        Binding("ctrl+question_mark", "show_help", "Help"),
        Binding("ctrl+l", "cycle_mode", "Cycle Mode"),
    ]

    state: reactive[LauncherState | None] = reactive(None)
    terminal_too_small: reactive[bool] = reactive(False)

    def __init__(self, root: str | Path) -> None:
        super().__init__()
        self.root = Path(root)
        self.memory = MemoryManager(self.root)
        self.lifecycle: SessionLifecycle | None = None
        self.output_history: list[str] = []
        self.memory_entries: list[MemoryEntry] = []
        self.onboarding_active = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Container(id="shell"):
            yield Static("", id="resize-warning")
            with Vertical(id="main-grid"):
                with Horizontal(id="top-panels"):
                    yield Static("Memory panel placeholder", id="memory-panel", classes="panel")
                    yield RichLog(id="output-panel", classes="panel", wrap=True, highlight=True)
                with Vertical(id="input-panel", classes="panel"):
                    yield Static("Input", id="input-label")
                    yield Input(placeholder="Type here...", id="input-box")
            yield Static("", id="status-bar")
        yield Footer()

    async def on_mount(self) -> None:
        if onboarding_required(self.root):
            context = build_onboarding_context(self.root)
            self.onboarding_active = True
            self.push_screen(
                OnboardingScreen(
                    {
                        "model_tier": context.suggested_model_tier,
                        "gpu_type": context.gpu_type,
                        "gpu_mode": context.gpu_mode,
                        "drive_speed": (
                            f"{context.drive_speed_mbps:.0f}MB/s" if context.drive_speed_mbps is not None else "n/a"
                        ),
                    }
                )
            )
            self._write_output("Onboarding required before launcher start.")
            self._update_layout_visibility()
            return
        self.refresh_state()
        settings = read_user_settings_if_exists(self.root) or {}
        state = self.state or load_launcher_state(self.root)
        self.lifecycle = SessionLifecycle(
            memory=self.memory,
            agent_name=state.agent_name,
            active_project=state.active_project,
            user_name=str(settings.get("user_name", "")).strip() or None,
        )
        self.memory_entries = await self.lifecycle.on_launch()
        self._refresh_memory_panel()
        self._write_output("InfiniteAI launcher ready.")
        if self.memory_entries:
            self._write_output(f"Loaded {len(self.memory_entries)} memory entries for {state.active_project}.")
        else:
            self._write_output(f"No prior memory entries for {state.active_project}.")
        self._update_layout_visibility()

    def on_resize(self) -> None:
        self._update_layout_visibility()

    def watch_state(self, _old: LauncherState | None, new: LauncherState | None) -> None:
        if new is None:
            return
        self.title = (
            f"{new.agent_name} · Mode: {new.mode.upper()} · "
            f"{new.model_name} · Project: {new.active_project} · GPU: {new.gpu_label}"
        )
        status_parts = [
            f"Model {new.model_tier}",
            f"GPU {new.gpu_type}",
            f"RAM {new.ram_gb:.1f}GB",
            f"Port {new.port}",
            f"Online {'yes' if new.online else 'no'}",
        ]
        if new.usb_speed_mbps is not None:
            status_parts.append(f"USB {new.usb_speed_mbps:.0f}MB/s")
        self.query_one("#status-bar", Static).update(" | ".join(status_parts))
        self._refresh_memory_panel()
        self.notify(f"Mode: {new.mode.upper()}", timeout=2)

    def refresh_state(self) -> None:
        self.state = load_launcher_state(self.root)

    def action_cycle_mode(self) -> None:
        self.state = cycle_launcher_mode(self.root)

    def action_show_help(self) -> None:
        self.push_screen(HelpScreen())

    async def action_new_session(self) -> None:
        if self.lifecycle is None:
            self.refresh_state()
            state = self.state or load_launcher_state(self.root)
            self.lifecycle = SessionLifecycle(
                memory=self.memory,
                agent_name=state.agent_name,
                active_project=state.active_project,
            )
        summary = self._session_summary("Session reset requested")
        await self.lifecycle.on_new_session(summary)
        self.memory_entries = self.memory.read_recent_entries(
            active_project=self.lifecycle.active_project,
            agent_name=self.lifecycle.agent_name,
        )
        self.query_one("#input-box", Input).value = ""
        self._refresh_memory_panel()
        self._write_output("New session requested. Memory mined before reset.")

    def action_memory_browser(self) -> None:
        drawers = list_drawers(self.root)
        if not drawers:
            self._write_output("No memory drawers available.")
            return
        self._write_output("Recent memory drawers:")
        for drawer in drawers[-10:]:
            self._write_output(f"{drawer.wing}/{drawer.hall}/{drawer.room}/{drawer.drawer}")

    def action_tool_manager(self) -> None:
        for server in list_tool_servers(self.root):
            self._write_output(
                f"{server['name']}: enabled={server['enabled']} tools={server['tool_count']} {server['description']}"
            )

    def action_project_switcher(self) -> None:
        projects = list_projects(self.root)
        self._write_output("Projects:")
        for project in projects:
            suffix = " (archived)" if project.archived else ""
            self._write_output(f"{project.name}{suffix}")

    def action_machine_manager(self) -> None:
        state = self.state or load_launcher_state(self.root)
        if state.docker_mode:
            self.notify("Machine manager unavailable in Docker mode.", severity="warning")
            return
        machines = list_machines(self.root)
        self._write_output(f"Machine storage: {total_machine_storage(self.root)} bytes")
        for machine in machines:
            self._write_output(
                f"{machine.machine_id} [{machine.display_name}] gpu={machine.gpu_mode} model={machine.model_override or '-'}"
            )

    def action_gpu_settings(self) -> None:
        machines = list_machines(self.root)
        if not machines:
            self._write_output("No machine profiles available.")
            return
        self._write_output(f"GPU mode: {machines[0].gpu_mode}")

    async def action_save_memory(self) -> None:
        if self.lifecycle is None:
            self.refresh_state()
            state = self.state or load_launcher_state(self.root)
            self.lifecycle = SessionLifecycle(
                memory=self.memory,
                agent_name=state.agent_name,
                active_project=state.active_project,
            )
        input_box = self.query_one("#input-box", Input)
        payload = input_box.value.strip() or self._session_summary("Manual memory save")
        entry = await self.lifecycle.on_task_complete(payload)
        self.memory_entries = self.memory.read_recent_entries(
            active_project=self.lifecycle.active_project,
            agent_name=self.lifecycle.agent_name,
        )
        self._refresh_memory_panel()
        self._write_output(f"Saved memory entry: {entry.topic}.")
        input_box.value = ""

    def action_apply_update(self) -> None:
        result = check_for_updates(self.root, manual=True)
        self._write_output(result.message)
        if not result.available or result.manifest is None:
            return
        changed = apply_updates(self.root, manifest=result.manifest, manual=True)
        self._write_output(f"Updated files: {', '.join(changed)}")

    async def switch_active_project(self, project_name: str, *, create: bool = False, archive: bool = False) -> None:
        if archive:
            archive_project(self.root, project_name)
            self._write_output(f"Archived project: {project_name}")
        else:
            if create:
                create_project(self.root, project_name)
            active = switch_project(self.root, project_name)
            settings = read_user_settings_if_exists(self.root) or {}
            self.refresh_state()
            state = self.state or load_launcher_state(self.root)
            self.lifecycle = SessionLifecycle(
                memory=self.memory,
                agent_name=state.agent_name,
                active_project=active,
                user_name=str(settings.get("user_name", "")).strip() or None,
            )
            self.memory_entries = await self.lifecycle.on_launch()
            self._refresh_memory_panel()
            self._write_output(f"Switched project: {active}")

    async def set_gpu_mode(self, mode: str) -> None:
        machines = list_machines(self.root)
        if not machines:
            raise RuntimeError("No machine profiles available.")
        set_machine_gpu_mode(self.root, machines[0].machine_id, mode)
        self.refresh_state()
        self._write_output(f"GPU mode updated: {mode}")

    async def action_quit(self) -> None:
        summary = self._session_summary("Launcher quit requested")
        if self.lifecycle is not None:
            await self.lifecycle.on_quit(summary)
            self.memory_entries = self.memory.read_recent_entries(
                active_project=self.lifecycle.active_project,
                agent_name=self.lifecycle.agent_name,
            )
            self._refresh_memory_panel()
        self.exit()

    def _update_layout_visibility(self) -> None:
        self.terminal_too_small = self.size.width < 80 or self.size.height < 24
        warning = self.query_one("#resize-warning", Static)
        main = self.query_one("#main-grid", Vertical)
        if self.terminal_too_small:
            warning.update("Terminal too small. Resize to at least 80x24.")
            warning.display = True
            main.display = False
        else:
            warning.display = False
            main.display = True

    async def complete_onboarding(self, values: dict[str, str] | None = None) -> None:
        screen = self.screen
        if not isinstance(screen, OnboardingScreen) and values is None:
            raise RuntimeError("Onboarding screen is not active.")
        payload = values or screen.collect()
        answers = OnboardingAnswers(
            user_name=payload.get("user_name", "").strip(),
            agent_name=payload.get("agent_name", "").strip() or "InfiniteAI",
            agent_mode=payload.get("agent_mode", "").strip() or "architect",
            brave_search_api_key=payload.get("brave_search_api_key", "").strip(),
            auto_update_check=str(payload.get("auto_update_check", "false")).strip().lower() == "true",
            model_tier_override=None,
            gpu_mode=build_onboarding_context(self.root).gpu_mode,
        )
        complete_onboarding(self.root, answers)
        if isinstance(screen, OnboardingScreen):
            screen.dismiss(payload)
        self.onboarding_active = False
        self.refresh_state()
        settings = read_user_settings_if_exists(self.root) or {}
        state = self.state or load_launcher_state(self.root)
        self.lifecycle = SessionLifecycle(
            memory=self.memory,
            agent_name=state.agent_name,
            active_project=state.active_project,
            user_name=str(settings.get("user_name", "")).strip() or None,
        )
        self.memory_entries = await self.lifecycle.on_launch()
        self._refresh_memory_panel()
        self._write_output("Onboarding complete.")
        self._write_output("InfiniteAI launcher ready.")

    def _write_output(self, message: str) -> None:
        self.output_history.append(message)
        self.query_one(RichLog).write(message)

    def _refresh_memory_panel(self) -> None:
        state = self.state or load_launcher_state(self.root)
        lines = [f"Project: {state.active_project}", f"Mode: {state.mode.upper()}"]
        if self.memory_entries:
            lines.append("")
            for entry in self.memory_entries[-5:]:
                lines.append(f"[{entry.topic}] {entry.content}")
        else:
            lines.append("")
            lines.append("No stored memory yet.")
        self.query_one("#memory-panel", Static).update("\n".join(lines))

    def _session_summary(self, reason: str) -> str:
        snippets = self.output_history[-5:]
        if snippets:
            return f"{reason}: " + " | ".join(snippets)
        return reason


def run_launcher(root: str | Path = ".") -> None:
    try:
        app = InfiniteAILauncher(root)
        app.run()
    except Exception as exc:
        print(f"InfiniteAI failed to start: {exc}")
        raise SystemExit(1) from None


if __name__ == "__main__":
    run_launcher()
