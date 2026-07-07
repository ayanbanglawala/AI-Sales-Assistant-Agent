from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        # A brand-new process never has the background agent thread running,
        # even if the DB row was left saying is_running=True by a previous
        # process (e.g. the dev-server autoreloader restarting mid-cycle, or
        # a crash). Reconcile on every startup so the UI never shows "Agent
        # live" when nothing is actually polling the inbox.
        try:
            from django.db import connection
            from core.models import AgentRunState
            if AgentRunState._meta.db_table in connection.introspection.table_names():
                state = AgentRunState.load()
                if state.is_running:
                    state.is_running = False
                    state.save(update_fields=["is_running"])
        except Exception:
            pass