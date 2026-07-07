"""
agent_runner.py
================
Manages the single background thread that keeps the AI agent "running" —
checking the inbox every AGENT_CHECK_INTERVAL_SECONDS, exactly like the
terminal app's InboxMonitor, until the user clicks Stop.
"""

import threading
import time
import traceback

from django.conf import settings


class _AgentRunner:
    def __init__(self):
        self._thread = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    @property
    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        with self._lock:
            if self.is_running:
                return False

            from core.models import AgentRunState
            from django.utils import timezone
            state = AgentRunState.load()
            state.is_running = True
            state.started_at = timezone.now()
            state.last_error = ""
            state.save()

            self._stop_event.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            return True

    def stop(self):
        with self._lock:
            self._stop_event.set()
            from core.models import AgentRunState
            state = AgentRunState.load()
            state.is_running = False
            state.save()
            return True

    def _loop(self):
        import django
        from core import agent_bridge
        from core.models import AgentRunState

        agent_bridge.log_activity("Agent started — monitoring inbox.", level="success", source="agent")

        while not self._stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                summary = agent_bridge.process_one_cycle()
                elapsed = time.monotonic() - cycle_started
                if summary["processed"]:
                    agent_bridge.log_activity(
                        f"Cycle complete in {elapsed:.1f}s — {summary['processed']} email(s) processed, "
                        f"{summary['meetings']} meeting(s) scheduled, {summary['replies']} repl(y/ies) sent.",
                        level="info", source="agent",
                    )
                if elapsed > settings.AGENT_CHECK_INTERVAL_SECONDS:
                    agent_bridge.log_activity(
                        f"Cycle took {elapsed:.1f}s, longer than the {settings.AGENT_CHECK_INTERVAL_SECONDS}s "
                        "check interval — Graph API calls or the LLM are the bottleneck this cycle, not a hang.",
                        level="warning", source="agent",
                    )
            except Exception as e:
                trace = traceback.format_exc()
                try:
                    state = AgentRunState.load()
                    state.last_error = f"{e}"
                    state.save()
                except Exception:
                    pass
                agent_bridge.log_activity(f"Agent cycle failed: {e}", level="error", source="agent")
                print(trace)

            # Sleep in small slices so Stop responds quickly instead of
            # waiting out the full interval.
            slept = 0
            while slept < settings.AGENT_CHECK_INTERVAL_SECONDS and not self._stop_event.is_set():
                time.sleep(1)
                slept += 1

        agent_bridge.log_activity("Agent stopped.", level="warning", source="agent")


runner = _AgentRunner()