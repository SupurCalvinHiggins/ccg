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
- The browser container always keeps a Docker log (json-file) so start.py can detect when it's ready. It holds only the ready signal and gocryptfs's prompts, and it's deleted with the container on `down`.
- If the terminal is closed while ccg is running, the containers keep running and start.py then says it's already running. Run `docker compose down` in the folder to clear it.
