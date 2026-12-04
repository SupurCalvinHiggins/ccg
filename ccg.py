#!/usr/bin/env python3
"""Code Co-occurrence Graphs.

    python3 ccg.py ui                          (Linux/macOS; py ccg.py on Windows)
    python3 ccg.py import <file> [file...]     copy files into the app's encrypted /data
    options: --debug, --no-update

Standard library only: this runs on the host, outside any virtualenv.
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import threading
import traceback
import webbrowser

ROOT = os.path.dirname(os.path.realpath(__file__))
IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

SEE_README = 'See "Installation" in README.md'
CMD = "py ccg.py" if os.name == "nt" else "python3 ccg.py"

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
    text = f"\r\n{B}  {TITLE}Code Co-occurrence Graphs is ready{RESET}\r\n"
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


def rerun():
    return " ".join([CMD, *sys.argv[1:]])


def browser_container(include_stopped=False):
    flags = ["-a", "-q"] if include_stopped else ["-q"]
    ids = compose("ps", *flags, "browser", cwd=ROOT, capture_output=True, text=True).stdout.split()
    return ids[0] if ids else ""


def quiet(*args):
    return run(["docker", "compose", *args])


def detached():
    """Popen arguments for a process that outlives this terminal and ignores its Ctrl-C."""
    if IS_WINDOWS:
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {"start_new_session": True}


def launch_detached(argv):
    """Start a background process with no console window of its own."""
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, **({} if DEBUG else HIDDEN), **detached())


def start_guard():
    """Run `docker compose down` once this process ends, however it ends."""
    return subprocess.Popen(
        [sys.executable, "-I", "-c", "import subprocess, sys; sys.stdin.read(); subprocess.run(['docker', 'compose', 'down'])"],
        stdin=subprocess.PIPE,
        cwd=ROOT,
        **HIDDEN,
        **detached(),
    )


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
        return f"Docker is not installed. {SEE_README}, then run {rerun()} again."

    ok, ostype, error = docker_info()
    if not ok and IS_LINUX and "permission denied" in error:
        return f"Your user can't use Docker (it needs to be in the docker group). {SEE_README}, then run {rerun()} again."
    if not ok:
        if IS_LINUX:
            return f"Docker isn't running. Start it (for example `sudo systemctl start docker`), then run {rerun()} again."
        return f"Docker isn't running. Open Docker Desktop, wait until it says it's running, then run {rerun()} again."

    if IS_WINDOWS and ostype == "windows":
        return f"Docker is set to Windows containers. Switch it to Linux containers in Docker Desktop. {SEE_README}, then run {rerun()} again."

    if run(["docker", "compose", "version"]) != 0:
        return f"Docker Compose is missing. {SEE_README}, then run {rerun()} again."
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


def check_for_update(args):
    if args.no_update:
        return None
    if not shutil.which("git"):
        print(f"Can't check for updates: git is not installed. {SEE_README}.", file=sys.stderr)
        return None
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0 or os.path.normcase(os.path.realpath(top.stdout.strip())) != os.path.normcase(ROOT):
        print(f"Can't check for updates: this folder isn't a git clone of ccg. {SEE_README}.", file=sys.stderr)
        return None
    try:
        fetched = run(["git", "fetch", "--quiet"], env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=20)
    except subprocess.TimeoutExpired:
        fetched = 1
    if fetched != 0:
        print("Can't check for updates (no internet connection?).", file=sys.stderr)
        return None
    behind = subprocess.run(["git", "rev-list", "--count", "HEAD..@{u}"], capture_output=True, text=True)
    if behind.returncode != 0 or behind.stdout.strip() in ("", "0") or not sys.stdin.isatty():
        return None
    try:
        reply = input("An update to ccg is available. Update now? [y/N] ")
    except EOFError:
        return None
    if reply.strip().lower() not in ("y", "yes"):
        return None
    if subprocess.run(["git", "pull", "--ff-only"]).returncode != 0:
        print("Update failed; starting the current version.", file=sys.stderr)
        return None
    print(f"ccg was updated. Run it again: {rerun()}", file=sys.stderr)
    return 1


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ReadyWatcher(threading.Thread):
    """Polls the browser container until xpra is listening, then shows the
    ready text and attaches/opens the app."""

    def __init__(self, xpra, port, container):
        super().__init__(daemon=True)
        self.xpra = xpra
        self.port = port
        self.container = container
        self.stopping = threading.Event()

    def run(self):
        probe = ["docker", "exec", self.container, "nc", "-z", "127.0.0.1", "10000"]
        while not self.stopping.wait(1):
            if run(probe) == 0:
                if not self.stopping.is_set():
                    out(ready_block(bool(self.xpra), f"http://127.0.0.1:{self.port}/"))
                    self.open_app()
                return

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


def ui():
    if browser_container():
        print(
            "Code Co-occurrence Graphs is already running. Use the open window, or close it first.",
            file=sys.stderr,
        )
        return 1

    xpra = find_xpra()
    port = free_port()
    os.environ["XPRA_PORT"] = str(port)

    guard = start_guard()
    watcher = None
    try:
        print("Building (this can take several minutes)...", flush=True)
        if quiet("create", "--build") != 0:
            print(
                f"Build failed. Check your internet connection and free disk space, then run {rerun()} again (add --debug to see why).",
                file=sys.stderr,
            )
            return 1
        if quiet("start", "api", "xpra-relay") != 0:
            print("Could not start - rerun with --debug to see why.", file=sys.stderr)
            return 1

        container = browser_container(include_stopped=True)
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

        watcher = ReadyWatcher(xpra, port, container)
        watcher.start()

        code = subprocess.run(["docker", "start", "-ai", container]).returncode
        if code == 12:
            print(f"Wrong password. Run {rerun()} to try again.", file=sys.stderr)
        elif code == 9:
            print(
                f"The password was empty or the two entries didn't match. Run {rerun()} again.",
                file=sys.stderr,
            )
        return code
    except KeyboardInterrupt:
        return 130
    finally:
        if watcher:
            watcher.stop()
        guard.stdin.close()
        try:
            guard.wait()
        except KeyboardInterrupt:
            pass


def copy_in(container, path, name):
    with open(path, "rb") as src:
        result = subprocess.run(
            ["docker", "exec", "-i", container, "sh", "-c", 'set -C; cat > "/data/$1"', "sh", name],
            stdin=src,
        )
    return result.returncode == 0


def delete_originals(files):
    """files: (as typed, absolute path) pairs."""
    shred = shutil.which("shred")
    if shred:
        for arg, path in files:
            subprocess.run([shred, "-u", "-z", "-n", "3", path], check=True)
            print(f"  securely deleted {arg}")
        return

    cipher = shutil.which("cipher") if os.name == "nt" else None
    for arg, path in files:
        os.remove(path)
        print(f"  deleted {arg}")

    if cipher:
        print("Overwriting freed disk space (cipher /w) -- this can take a while...")
        for folder in sorted({os.path.dirname(path) for _, path in files}):
            subprocess.run([cipher, f"/w:{folder}"], stdout=subprocess.DEVNULL)
        print("  done.")
    else:
        sys.stdout.flush()
        print("warning: no secure-delete tool ('shred' or 'cipher') is available here -- this was a", file=sys.stderr)
        print("plain delete (no overwrite guarantee; note secure deletion gives no strong guarantee", file=sys.stderr)
        print("on SSDs or journaled/copy-on-write filesystems either).", file=sys.stderr)
        print(f"{SEE_README}.", file=sys.stderr)


def import_files(files):
    container = browser_container()
    if not container:
        print(f"ccg isn't running. Start it first: {CMD} ui", file=sys.stderr)
        return 1

    print("Copying into the sandboxed browser's encrypted volume:")
    for arg, path in files:
        name = os.path.basename(path)
        print(f"  {arg} -> browser:/data/{name}")
        if not copy_in(container, path, name):
            print(f"copy failed for {arg}", file=sys.stderr)
            return 1

    print()
    try:
        reply = input("Delete the original file(s) from this machine now? [y/N] ")
    except EOFError:
        reply = ""
    if reply.strip().lower() not in ("y", "yes"):
        print("Leaving original files in place.")
        return 0

    delete_originals(files)
    return 0


def main():
    global DEBUG
    parser = argparse.ArgumentParser(prog="ccg.py", description="Code Co-occurrence Graphs.")
    parser.add_argument("command", choices=["ui", "import"])
    parser.add_argument("files", nargs="*", help="files to copy into the app (import only)")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show the normally hidden docker/xpra output",
    )
    parser.add_argument(
        "--no-update",
        action="store_true",
        help="don't check for a newer version",
    )
    args = parser.parse_intermixed_args()
    if args.command == "ui" and args.files:
        parser.error("ui takes no files")
    if args.command == "import" and not args.files:
        parser.error("import needs at least one file")
    DEBUG = args.debug

    files = [(arg, os.path.realpath(arg)) for arg in args.files]
    for arg, path in files:
        if not os.path.isfile(path):
            print(f"not a file: {arg}", file=sys.stderr)
            return 1

    os.chdir(ROOT)
    enable_ansi_on_windows()
    os.makedirs("encrypted-volume", exist_ok=True)
    os.environ["DEBUG"] = "1" if DEBUG else "0"
    os.environ["LOG_DRIVER"] = "json-file" if DEBUG else "none"

    code = check_for_update(args)
    if code is not None:
        return code

    problem = ensure_docker()
    if problem:
        print(problem, file=sys.stderr)
        return 1

    if args.command == "ui":
        return ui()
    return import_files(files)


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
