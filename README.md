# ccg

A (vibe-coded) tool to visualize code co-occurence graphs.

## Overview

If you want to understand your codebook's global structure and you have:
1. Dozens of coded interview transcripts
1. Thousands of coded quotes
1. Hundreds of codes
code co-occurence graphs (CCGs) may help.

In codebooks, transitive relationships like `A~B` and `B~C` so `A~C` are implict. Although code `A`'s description may mention code `B`, and code `B`'s description may mention code `C`, noticing the relationship between `A` and `C` through `B` requires additional effort. With large datasets, manually identifying higher-order relationships becomes intractable: if $$n$$ is the codebook size, the number of potential relationships is $$2^n$$. Even the number of potential second-order relationships -- $\frac{n^2}{2} - \frac{n}{2}$$ -- quickly becomes infeasible. CCGs solve this problem by visualizing "reasonable" higher-order relationships between codes. Researchers can then analyze this smaller set of candidate relationships.

## Installation

Do the following:
1. Install `git`.
1. Install `docker`.
1. Clone the repository with `git`.

## Usage

Do the following:
1. Export your codebook as a CSV file in this format:
```csv
participant,codes
<name>,<code1>|<code2>|...|<codeN>
```
1. Run `docker compose up -d --build` in the repository root to start the server.
1. Open `http://localhost:8080` in a web browser.
1. Upload your codebook CSV. **Your data will remain on your device. Your data will NOT be saved, copied or sent over the internet.**
1. When you are done, run `docker compose down` to stop the server.

TODO: Xpra's port on 127.0.0.1 has no authentication by choice -- any other local account on a shared machine could attach.

TODO: tmpfs-backed paths (chromium profile, numba cache, gocryptfs's /data mountpoint) can still be paged to host swap under memory pressure if the host has swap enabled -- disable swap or use encrypted swap.

TODO: `import.py <file>` puts the filename in the host shell's history -- use generic filenames if they might be participant-identifying.

## TODO: README updates needed for the Xpra swap

The remote-display stack changed from X11 socket passthrough / `Xvfb + fluxbox + x11vnc + websockify + noVNC` to a single `xpra` server, and `compose.vnc.yaml`/`compose.x11.yaml` were merged into `compose.yml`, used on every OS. The following needs updating above (left as-is for you to edit):

- Usage still says to run `docker compose up -d --build`, open `http://localhost:8080`, and `docker compose down`. That no longer works: the `proxy` service is gone, and the browser container needs an interactive tty for the passphrase. Use `start.py` instead; closing the browser window stops everything.
- Document installing the native **Xpra client** (Linux/Mac/Windows) as the recommended way to connect: `start.py` detects it and attaches automatically. Without it, start.py opens Xpra's HTML5 client at `http://127.0.0.1:<port>/` in the default browser.
- Non-pixel channels left on: clipboard (both directions) and window titles. File transfer, open-url, printing and audio are off.
- The browser container always keeps a Docker log (json-file) so start.py can detect when it's ready. It holds only the ready signal and gocryptfs's prompts, and it's deleted with the container on `down`.
- The `proxy` service (host `localhost:8080` → api) was removed, because it exposed api's last result (`/api/status`) to anything on the host.
- `start.py --debug` shows the suppressed build/container logs (troubleshooting). It replaces `DEBUG=1`.
- Display tuning for speed over sharpness (blur while moving is expected): the server uses `--refresh-rate=144 --video-encoders=none --encodings=jpeg,rgb` and Chromium runs with `--disable-frame-rate-limit` (`browser/entrypoint.sh`). start.py attaches the native client with `--speed=100 --min-speed=100`.
- Known limit: dragging the graph tops out around 60 fps. The Xpra client forwards mouse movement at roughly 85 events/s, and Chromium merges them into about one redraw per frame. Panning is limited by Xpra's encoding instead.
- With the frame-rate limit off, Chromium renders as fast as it can while the graph animates, so expect high CPU use during layout and dragging.
- `start.sh`/`start.ps1` were replaced by one cross-platform `start.py`: run `python3 start.py` (or `./start.py`) on Linux/macOS, `py start.py` on Windows. Python 3 must be installed on the host. It's usually there on Linux, but not by default on Windows or newer macOS.
- The app's "Choose file" picker opens in `/data`, the decrypted data folder where `import.py` puts files.
- `import.sh`/`import.ps1` were replaced by one cross-platform `import.py`: `python3 import.py <files>` on Linux/macOS, `py import.py <files>` on Windows. File paths are now relative to where you run it, and it only looks for this project's browser container.
- start.py and import.py no longer install anything. If something is missing they stop (or, for the Xpra viewer, warn and continue) with a message pointing to the **Installation** section, which must now document, per OS: installing Docker Desktop (macOS/Windows) or Docker Engine plus the Compose plugin (Linux); on Linux, adding the user to the `docker` group (`sudo usermod -aG docker $USER`, then log out and back in); on Windows, setting Docker Desktop to Linux containers; optionally, the Xpra viewer (without it the app opens in the web browser); optionally, a secure-delete tool for import.py (`shred`; on macOS, `brew install coreutils`); and Python 3. start.py doesn't start Docker either: if Docker isn't running, it says so and stops, so the Installation/Usage text should tell users to start Docker (Docker Desktop, or `sudo systemctl start docker`) first.
- The Xpra port is no longer fixed at 10001: start.py picks a free port each run, so the browser link changes per run.
- ccg now also stops when the Xpra window disconnects (closing the viewer or the browser tab; reloading the tab counts too), not only when the app window is closed.
- start.py refuses to start a second copy while ccg is already running.
- Docker Desktop setup hurdles to mention: installing it needs admin rights (university-managed laptops may not allow it); Windows needs WSL 2 and virtualization turned on; the first launch shows a sign-in/terms screen; users should check Docker Desktop's licence terms cover their institution.
- Python on Windows: install it from python.org; typing `python` may open the Microsoft Store instead. Run `py start.py`. If start.py fails on Windows, it waits for Enter before closing, so a double-clicked window doesn't vanish before the error can be read (import.py too).
- Getting the code without git: GitHub's "Download ZIP" works. Data lives in `encrypted-volume/` inside that folder, so re-downloading into a new folder starts empty unless `encrypted-volume/` is moved over.
- A forgotten password means the data is gone. `encrypted-volume/` is safe to back up because it's encrypted. A wrong password, or mismatched passwords on first run, now ends with a message saying to run start.py again.
- The first run needs internet and takes several minutes; later runs are quick. A failed build now suggests checking the internet connection and free disk space.
- Nothing appears on screen while typing the password.
- Exporting from Excel: save as "CSV UTF-8". The header must be exactly `participant,codes`, and spaces around `|` become part of the code name.
- macOS may block Xpra.app the first time it's opened: right-click it and choose Open.
- Data files saved in the repository folder (`.csv`, `.tsv`, `.xlsx`, `.xls`, `.docx`, `.txt`) are ignored by git, and nothing but the app's own files goes into the Docker image.
- If the terminal is closed while ccg is running, the containers keep running and start.py then says it's already running. Run `docker compose down` in the folder to clear it.
