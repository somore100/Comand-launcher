"""Command Vault entry point."""
import sys
import time
from cmdvault.app import CommandVault
from cmdvault.instance import ALREADY_RUNNING, acquire_single_instance_lock, notify_running_instance


def run_gui():
    app_ref = {}

    def on_show():
        app = app_ref.get("app")
        if app is not None:
            app._post_to_main_thread(app._show_window)

    # Take the single-instance lock first, before loading anything or opening a window. Checking for a
    # running instance and THEN taking the lock left a gap where two quick launches both started, and the
    # second one's saves overwrote the first's.
    handle = acquire_single_instance_lock(on_show, strict=True)
    if handle is ALREADY_RUNNING:
        # The other instance may still be starting up and publishing its port; give it a moment.
        for _ in range(20):
            if notify_running_instance():
                return 0
            time.sleep(0.15)
        print("Command Vault is already running but did not respond.", file=sys.stderr)
        return 1
    app = CommandVault(instance_lock=handle)
    app_ref["app"] = app
    app.mainloop()
    return 0


if __name__ == "__main__":
    if "--mcp" in sys.argv[1:]:
        # Headless Model Context Protocol server for AI assistants (see cmdvault/mcp_server.py).
        from cmdvault.mcp_server import serve
        sys.exit(serve())
    if sys.argv[1:2] in (["--run"], ["--list"]):
        # Run an entry from a script or another program (see cmdvault/cli.py).
        from cmdvault.cli import main as cli
        sys.exit(cli(sys.argv[1:]))
    if sys.argv[1:2] == ["--api"]:
        # Local web API for other programs on this computer (see cmdvault/api.py).
        from cmdvault.api import main as api
        sys.exit(api(sys.argv[1:]))
    if "--selftest" in sys.argv[1:]:
        # Built-in check of the real functionality, in a throw-away home folder (see cmdvault/selftest.py).
        from cmdvault.selftest import main as selftest
        sys.exit(selftest(sys.argv[1:]))
    sys.exit(run_gui())
