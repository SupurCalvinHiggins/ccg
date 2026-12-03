#!/usr/bin/env python3
import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import traceback
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

READY_SENTINEL = "@@CCG:READY@@"

SEE_README = 'See "Installation" in README.md'

DEBUG = False
HIDDEN = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


BAR = "\033[1;36m"
TITLE = "\033[1;97m"
LINK = "\033[4;38;5;30m"
RESET = "\033[0m"
B = f"{BAR}┃{RESET}"


def out(text):
    """Write UTF-8 bytes straight to the terminal, like the container did."""
    sys.stdout.flush()
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def enable_ansi_on_windows():
    if not IS_WINDOWS:
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def banner(first_run):
    lines = [f"\n{B}  {TITLE}Code Co-occurrence Graphs{RESET}\n", f"{B}\n"]
    step = 1
    if first_run:
        lines.append(
            f"{B}  {step}. Create your password below. Write it down: it cannot be recovered.\n"
        )
        step += 1
    lines.append(f"{B}  {step}. Enter your password below to unlock your data.\n")
    step += 1
    lines.append(f"{B}  {step}. Once ready, the application will open automatically.\n")
    step += 1
    lines.append(f"{B}  {step}. To stop, close the application.\n")
    lines.append(f"{B}\n\n")
    return "".join(lines)


def ready_block(has_client, url):
    text = f"{B}  {TITLE}Code Co-occurrence Graphs is ready{RESET}\r\n"
    if not has_client:
        text += f"{B}\r\n"
        text += (
            f"{B}  Native xpra client not found - recommended for best performance.\r\n"
        )
        text += f"{B}  {LINK}{url}{RESET}\r\n"
        text += f"{B}  {SEE_README} to install it.\r\n"
    return text + "\r\n"


def run(argv, **kwargs):
    """Run a command; output hidden unless --debug."""
    if not DEBUG:
        kwargs = {**HIDDEN, **kwargs}
    try:
        return subprocess.run(argv, **kwargs).returncode
    except OSError:
        return 127


def compose(*args, **kwargs):
    return subprocess.run(["docker", "compose", *args], **kwargs)


def quiet(*args):
    return run(["docker", "compose", *args])


def launch_detached(argv):
    """Start a background process with no console window of its own."""
    kwargs = {**({} if DEBUG else HIDDEN), "stdin": subprocess.DEVNULL}
    if IS_WINDOWS:
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(argv, **kwargs)


WINDOWS_DOCKER_DIR = os.path.join(
    os.environ.get("ProgramFiles", r"C:\Program Files"), "Docker", "Docker"
)
MACOS_DOCKER_BIN = "/Applications/Docker.app/Contents/Resources/bin"


def find_docker():
    """Make sure an installed docker CLI is on PATH; return its path."""
    for folder in (
        os.path.join(WINDOWS_DOCKER_DIR, "resources", "bin") if IS_WINDOWS else None,
        MACOS_DOCKER_BIN if IS_MACOS else None,
    ):
        if (
            folder
            and os.path.isdir(folder)
            and folder not in os.environ["PATH"].split(os.pathsep)
        ):
            os.environ["PATH"] += os.pathsep + folder
    return shutil.which("docker")


def docker_info():
    """(ok, ostype, error text) for the Docker daemon."""
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.OSType}}"],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False, "", ""
    return result.returncode == 0, result.stdout.strip(), result.stderr.lower()


def ensure_docker():
    """Check Docker is installed, usable and running. Returns an error message or None."""
    if not find_docker():
        return f"Docker is not installed. {SEE_README}, then run start.py again."

    ok, ostype, error = docker_info()
    if not ok and IS_LINUX and "permission denied" in error:
        return f"Your user can't use Docker (it needs to be in the docker group). {SEE_README}, then run start.py again."
    if not ok:
        if IS_LINUX:
            return "Docker isn't running. Start it (for example `sudo systemctl start docker`), then run start.py again."
        return "Docker isn't running. Open Docker Desktop, wait until it says it's running, then run start.py again."

    if IS_WINDOWS and ostype == "windows":
        return f"Docker is set to Windows containers. Switch it to Linux containers in Docker Desktop. {SEE_README}, then run start.py again."

    if run(["docker", "compose", "version"]) != 0:
        return f"Docker Compose is missing. {SEE_README}, then run start.py again."
    return None


def find_xpra():
    candidates = [shutil.which("xpra")]
    if IS_WINDOWS:
        folder = os.path.join(
            os.environ.get("ProgramFiles", r"C:\Program Files"), "Xpra"
        )
        candidates += [
            shutil.which("Xpra_cmd"),
            os.path.join(folder, "Xpra_cmd.exe"),
            os.path.join(folder, "Xpra.exe"),
        ]
    if IS_MACOS:
        candidates += [
            "/Applications/Xpra.app/Contents/Helpers/Xpra",
            "/Applications/Xpra.app/Contents/MacOS/Xpra",
        ]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ReadyWatcher(threading.Thread):
    """Waits for the browser container's ready sentinel, then shows the ready
    text and attaches/opens the app.

    Reads `docker compose logs -f browser` and stops reading on the first
    match, so it never depends on the log stream ending (the container goes
    quiet after its ready line unless --debug). If the stream ends without a
    match -- e.g. it was started before the container was running -- it
    simply follows the log again.
    """

    def __init__(self, xpra, port):
        super().__init__(daemon=True)
        self.xpra = xpra
        self.port = port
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
                if READY_SENTINEL in line:
                    self.proc.terminate()
                    if not self.stopping.is_set():
                        out(
                            ready_block(
                                bool(self.xpra), f"http://127.0.0.1:{self.port}/"
                            )
                        )
                        self.open_app()
                    return
            self.proc.wait()
            self.stopping.wait(1)

    def open_app(self):
        if self.xpra:
            launch_detached(
                [
                    self.xpra,
                    "attach",
                    f"tcp://127.0.0.1:{self.port}/",
                    "--speed=100",
                    "--min-speed=100",
                    "--opengl=no",
                ]
            )
        else:
            webbrowser.open(f"http://127.0.0.1:{self.port}/")

    def stop(self):
        self.stopping.set()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def _sigterm(*_):
    raise KeyboardInterrupt


def main():
    global DEBUG
    parser = argparse.ArgumentParser(description="Start Code Co-occurrence Graphs.")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show the normally hidden docker/xpra output",
    )
    DEBUG = parser.parse_args().debug

    os.chdir(ROOT)
    enable_ansi_on_windows()
    os.makedirs("encrypted-volume", exist_ok=True)
    os.environ["DEBUG"] = "1" if DEBUG else "0"
    os.environ["LOG_DRIVER"] = "json-file" if DEBUG else "none"

    problem = ensure_docker()
    if problem:
        print(problem, file=sys.stderr)
        return 1

    if compose("ps", "-q", "browser", capture_output=True, text=True).stdout.strip():
        print(
            "Code Co-occurrence Graphs is already running. Use the open window, or close it first.",
            file=sys.stderr,
        )
        return 1

    xpra = find_xpra()
    port = free_port()
    os.environ["XPRA_PORT"] = str(port)

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sigterm)

    watcher = None
    try:
        print("Building (this can take several minutes)...", flush=True)
        if quiet("create", "--build") != 0:
            print(
                "Build failed. Check your internet connection and free disk space, then run start.py again (add --debug to see why).",
                file=sys.stderr,
            )
            return 1
        if quiet("start", "api", "xpra-relay") != 0:
            print("Could not start - rerun with --debug to see why.", file=sys.stderr)
            return 1

        container = compose(
            "ps", "-a", "-q", "browser", capture_output=True, text=True
        ).stdout.strip()
        if not container:
            print(
                "Could not find the browser container - rerun with --debug to see why.",
                file=sys.stderr,
            )
            return 1

        out(
            banner(
                first_run=not os.path.exists(
                    os.path.join("encrypted-volume", "gocryptfs.conf")
                )
            )
        )

        watcher = ReadyWatcher(xpra, port)
        watcher.start()

        code = subprocess.run(["docker", "start", "-ai", container]).returncode
        if code == 12:
            print("Wrong password. Run start.py again to try again.", file=sys.stderr)
        elif code == 9:
            print(
                "The password was empty or the two entries didn't match. Run start.py again.",
                file=sys.stderr,
            )
        return code
    except KeyboardInterrupt:
        return 130
    finally:
        if watcher:
            watcher.stop()
        quiet("down")


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        traceback.print_exc()
        code = 1
    if code not in (0, 130) and os.name == "nt" and sys.stdin.isatty():
        try:
            input("Press Enter to close.")
        except EOFError:
            pass
    sys.exit(code)
