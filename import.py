#!/usr/bin/env python3
"""Copy files into the sandboxed browser's encrypted data volume (/data),
then (after confirming) delete the originals from this machine.

    python3 import.py interview_alice.csv interview_bob.csv   (Linux/macOS)
    py import.py interview_alice.csv interview_bob.csv        (Windows)

The browser must already be running (start.py). Standard library only: this
runs on the host, outside any virtualenv.
"""
import os
import shutil
import subprocess
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
SEE_README = 'See "Installation" in README.md'


def find_browser():
    """ID of this project's running browser container, '', or None if Docker is unreachable."""
    result = subprocess.run(
        ["docker", "compose", "ps", "-q", "browser"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""


def copy_in(container, path, name):
    with open(path, "rb") as src:
        result = subprocess.run(
            ["docker", "exec", "-i", container, "sh", "-c", 'cat > "/data/$1"', "sh", name],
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


def main(argv):
    if not argv:
        print("usage: import.py <file> [file...]", file=sys.stderr)
        return 1

    paths = [os.path.abspath(arg) for arg in argv]
    for arg, path in zip(argv, paths):
        if not os.path.isfile(path):
            print(f"not a file: {arg}", file=sys.stderr)
            return 1

    if not shutil.which("docker"):
        print(f"Docker is not installed. {SEE_README}.", file=sys.stderr)
        return 1

    container = find_browser()
    if container is None:
        print(f"Could not reach Docker Compose -- is Docker running? {SEE_README}.", file=sys.stderr)
        return 1
    if not container:
        print("no running 'browser' container found -- start it with start.py first", file=sys.stderr)
        return 1

    print("Copying into the sandboxed browser's encrypted volume:")
    for arg, path in zip(argv, paths):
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

    delete_originals(list(zip(argv, paths)))
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except Exception:
        traceback.print_exc()
        code = 1
    if code not in (0, 130) and os.name == "nt" and sys.stdin.isatty():
        try:
            input("Press Enter to close.")
        except EOFError:
            pass
    sys.exit(code)
