# ccg

A (vibe-coded) tool to visualize code co-occurence graphs.

## Overview

If you want to understand your codebook's global structure and you have:
1. Dozens of coded interview transcripts
1. Thousands of coded quotes
1. Hundreds of codes
code co-occurence graphs (CCGs) may help.

In codebooks, transitive relationships like `A~B` and `B~C` so `A~C` are implict. Although code `A`'s description may mention code `B`, and code `B`'s description may mention code `C`, noticing the relationship between `A` and `C` through `B` requires additional effort. With large datasets, manually identifying higher-order relationships becomes intractable: if $n$ is the codebook size, the number of potential relationships is $2^n$. Even the number of potential second-order relationships -- $\frac{n^2}{2} - \frac{n}{2}$ -- quickly becomes infeasible. CCGs solve this problem by visualizing "reasonable" higher-order relationships between codes. Researchers can then analyze this smaller set of candidate relationships.

## Prerequisites

TODO:
- TODO

## Installation

To install `ccg`, do the following:
1. Install required dependencies:
    - [`git`](https://git-scm.com/install/) to download and update `ccg`
    - [`uv`](https://docs.astral.sh/uv/getting-started/installation/) to start `ccg`
1. Install required platform-specific dependencies: 
    - **Windows-only**: 
        - [`Docker Desktop`](https://docs.docker.com/desktop/) to isolate and secure `ccg`
    - **MacOS-only**: 
        - [`Docker Desktop`](https://docs.docker.com/desktop/) to isolate and secure `ccg`
    - **Linux-only**: 
        - [`Docker Engine`](https://docs.docker.com/engine/install/) to isolate and secure `ccg`
        - [`docker-compose`](https://docs.docker.com/compose/install/linux/#install-using-the-repository) to use `Docker Engine`
1. Install optional dependencies:
    > [!NOTE]
    > `ccg` will still work without installing these dependencies
    - [`xpra`](https://github.com/Xpra-org/xpra/) to use `ccg` like a native application
1. Install optional platform-specific dependencies:
    > [!NOTE]
    > `ccg` will still work without installing these dependencies
    - **MacOS-only**:
        - TODO: coreutils for shred
    - **Linux-only**:
        - TODO (shred)
1. Reboot your computer.

## Setup

### Starting `ccg`

To start `ccg`, do the following:
1. Export your codebook(s) as `ccg`-formatted CSV file(s):
    > [!NOTE]
    > `ccg` requires the following CSV format:
    > ```csv
    > participant,codes
    > <name>,<code1>|<code2>|...|<codeN>
    > ```
    - **AtlasTI-only**:
        1. TODO
        2. TODO

1. Start `docker`:
    > [!NOTE]
    > TODO: might not need to start docker
    - **Windows-only**:
        - TODO
    - **MacOS-only**:
        - TODO
    - **Linux-only**
        - TODO: `sudo systemctl start docker`

1. Import your codebook(s) into `ccg`:
    > [!NOTE] 
    > Each codebook only needs to be imported once. Imported codebooks are encrypted and saved locally between sessions. They are never stored or shared remotely. After importing, unencrypted codebook files are deleted.
    
    > [!NOTE]
    > TODO: slow first run 

    > [!CAUTION]
    > TODO: filename leaks in shell history
    - **Windows-only**:
        1. TODO
    - **MacOS-only**:
        1. TODO
    - **Linux-only**:
        1. TODO

1. Start `ccg`:
    > [!NOTE]
    > TODO: missing xpra, slow first run.
    - **Windows-only**:
        1. TODO
    - **MacOS-only**:
        1. TODO
    - **Linux-only**:
        1. TODO: needs sudo?

1. Login to `ccg`:
    > [!NOTE]
    > password does not appear while typing

    > [!CAUTION]
    > TODO: strong password, dont forget password
    - TODO: create password (first run), enter password

### Stopping `ccg`

To stop `ccg`, do the following:
1. Close the `ccg` application or terminal.
    > [!NOTE]
    > Your current visualization will **not** be saved.

## Usage

TODO
- blur when moving expected
- `data` folder

## Advanced

### Debugging

TODO

### Backups

TODO
- Data lives in `encrypted-volume/` inside that folder, so re-downloading into a new folder starts empty unless `encrypted-volume/` is moved over.

### Security 

TODO

-  Xpra's port on 127.0.0.1 has no authentication by choice -- any other local account on a shared machine could attach.
- tmpfs-backed paths (chromium profile, numba cache, gocryptfs's /data mountpoint) can still be paged to host swap under memory pressure if the host has swap enabled -- disable swap or use encrypted swap.

concerning:
- No container keeps a Docker log unless `--debug` is used, and the browser container never does: with a terminal attached, its log would record anything typed before the password prompt appears, including the password. `ccg.py ui` instead checks whether the app is ready by running `nc -z 127.0.0.1 10000` inside the container once a second.
- If the terminal is closed while ccg is running, the containers keep running and `ccg.py ui` then says it's already running. Run `docker compose down` in the folder to clear it.
- `ccg.py` checks GitHub for a newer version on each run (both `ui` and `import`) and asks before updating with `git pull`; after updating it says to run it again and prints the command. `--no-update` turns the check off. Updating needs git and a `git clone`d folder (not a ZIP download); otherwise, or without internet, it prints a one-line note and starts as usual. Local edits to ccg's files can make the update fail; it then starts the current version.
- `start.py` and `import.py` were merged into one script, `ccg.py`: `python3 ccg.py ui` starts the app and `python3 ccg.py import <file> [file...]` copies files into the running app's encrypted `/data` (on Windows, `py ccg.py …`). Both take `--debug` and `--no-update`, in any position, and share the same update and Docker checks. `import` now fails with "ccg isn't running" if the app isn't started, and its "run again" hints repeat the exact command that was typed. `import` refuses to overwrite a file that's already in `/data` (including two files with the same name in one import); the originals are then kept. A symlinked file is resolved first, so the real file is what gets copied and deleted.
