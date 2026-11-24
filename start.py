#!/usr/bin/env python3
"""Start Code Co-occurrence Graphs on Linux, macOS or Windows.

    python3 start.py        (Linux/macOS; or ./start.py)
    py start.py             (Windows)

Set DEBUG=1 to see the suppressed docker/xpra output. Standard library only:
this runs on the host, outside any virtualenv.
"""
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
DEBUG = os.environ.get("DEBUG") == "1"
LINK_URL = "http://127.0.0.1:10001/"
# Printed by browser/entrypoint.sh once xpra is listening -- keep in sync.
READY_TEXT = "Code Co-occurrence Graphs is ready"
ATTACH_ARGS = ["attach", "tcp://127.0.0.1:10001/", "--speed=100", "--min-speed=100", "--opengl=no"]

HIDDEN = {} if DEBUG else {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


def compose(*args, **kwargs):
    return subprocess.run(["docker", "compose", *args], **kwargs)


def quiet(*args):
    return compose(*args, **HIDDEN).returncode


def launch_detached(argv):
    """Start a background process with no console window of its own."""
    kwargs = dict(HIDDEN, stdin=subprocess.DEVNULL)
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(argv, **kwargs)


class ReadyWatcher(threading.Thread):
    """Waits for the browser container's ready line, then attaches/opens it.

    Reads `docker compose logs -f browser` line by line and stops reading on
    the first match, so it never depends on the log stream ending (the
    container goes quiet after its ready line unless DEBUG=1). If the stream
    ends without a match -- e.g. it was started before the container was
    running -- it simply follows the log again.
    """

    def __init__(self, xpra):
        super().__init__(daemon=True)
        self.xpra = xpra
        self.stopping = threading.Event()
        self.proc = None

    def run(self):
        while not self.stopping.is_set():
            self.proc = subprocess.Popen(
                ["docker", "compose", "logs", "-f", "browser"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            for line in self.proc.stdout:
                if READY_TEXT in line:
                    self.proc.terminate()
                    if not self.stopping.is_set():
                        self.open_app()
                    return
            self.proc.wait()
            self.stopping.wait(1)

    def open_app(self):
        if self.xpra:
            launch_detached([self.xpra, *ATTACH_ARGS])
        else:
            webbrowser.open(LINK_URL)

    def stop(self):
        self.stopping.set()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def _sigterm(*_):
    raise KeyboardInterrupt


def main():
    os.chdir(ROOT)
    os.makedirs("encrypted-volume", exist_ok=True)

    os.environ["LOG_DRIVER"] = "json-file" if DEBUG else "none"
    xpra = shutil.which("xpra")
    os.environ["XPRA_CLIENT"] = "1" if xpra else "0"

    # Treat SIGTERM like Ctrl-C so the cleanup below still runs.
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sigterm)

    watcher = None
    try:
        print("Building (this can take several minutes)...", flush=True)
        if quiet("create", "--build") != 0:
            print("Build failed - rerun with DEBUG=1 to see why.", file=sys.stderr)
            return 1
        quiet("start", "api", "xpra-relay")

        container = compose("ps", "-a", "-q", "browser", capture_output=True, text=True).stdout.strip()
        if not container:
            print("Could not find the browser container - rerun with DEBUG=1 to see why.", file=sys.stderr)
            return 1

        watcher = ReadyWatcher(xpra)
        watcher.start()

        # Foreground and interactive: gocryptfs reads the password straight
        # from this terminal, through the container's own tty.
        return subprocess.run(["docker", "start", "-ai", container]).returncode
    except KeyboardInterrupt:
        return 130
    finally:
        if watcher:
            watcher.stop()
        quiet("down")


if __name__ == "__main__":
    sys.exit(main())
