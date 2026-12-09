# ccg

A (vibe-coded) tool to visualize code co-occurence graphs.

## Overview

If you want to understand your codebook's global structure and you have:
1. Dozens of coded interview transcripts
2. Thousands of coded quotes
3. Hundreds of codes
code co-occurence graphs (CCGs) may help.

In codebooks, transitive relationships like `A~B` and `B~C` so `A~C` are implict. Although code `A`'s description may mention code `B`, and code `B`'s description may mention code `C`, noticing the relationship between `A` and `C` through `B` requires additional effort. With large datasets, manually identifying higher-order relationships becomes intractable: if $n$ is the codebook size, the number of potential relationships is $2^n$. Even the number of potential second-order relationships -- $\frac{n^2}{2} - \frac{n}{2}$ -- quickly becomes infeasible. CCGs solve this problem by visualizing "reasonable" higher-order relationships between codes. Researchers can then analyze this smaller set of candidate relationships.

## Prerequisites

To install and use `ccg`, you should be able to:
- Install native applications
- Understand documentation written for technical users
- Navigate the filesystem and run specified commands using a terminal

Reach out if you do not meet these prerequisites. I will help you!

## Installation

To install `ccg`, do the following:
1. Install required dependencies:
    - [`git`](https://git-scm.com/install/) to download and update `ccg`
    - [`uv`](https://docs.astral.sh/uv/getting-started/installation/) to start `ccg`
2. Install required platform-specific dependencies: 
    - **Windows-only**: 
        - [`Docker Desktop`](https://docs.docker.com/desktop/setup/install/windows-install/) to isolate and secure `ccg`
    - **MacOS-only**: 
        - [`Docker Desktop`](https://docs.docker.com/desktop/setup/install/mac-install/) to isolate and secure `ccg`
    - **Ubuntu-only**: 
        - [`Docker Engine`](https://docs.docker.com/engine/install/) to isolate and secure `ccg`
        - [`docker-compose`](https://docs.docker.com/compose/install/Ubuntu/#install-using-the-repository) to use `Docker Engine`
3. Install optional dependencies:
    > **Note:**
    > `ccg` will still work without installing these dependencies
    - [`xpra`](https://github.com/Xpra-org/xpra/) to use `ccg` like a native application. `xpra` is highly recommended.
4. Install optional platform-specific dependencies:
    > **Note:**
    > `ccg` will still work without installing these dependencies
    - **MacOS-only**:
        - [`coreutils`](https://formulae.brew.sh/formula/coreutils) for more secure file deletion
    - **Ubuntu-only**:
        - [`coreutils`](https://wiki.debian.org/coreutils) for more secure file deletion
5. Reboot your computer.
6. Download `ccg`:
    - Open a terminal:
        - **Windows-only**: Open `powershell`
        - **MacOS-only**: Open `terminal`
        - **Ubuntu-only**: Open `terminal`
    - Navigate to the `Documents` folder:
        ```bash
        cd ~/Documents/
        ```
    - Clone the repository:
        ```bash
        git clone https://github.com/SupurCalvinHiggins/ccg
        ```
7. Install required Python dependencies:
    - Navigate to the `ccg` folder:
        ```bash
        cd ~/Documents/ccg/
        ``` 
    - Install required Python dependencies:
        ```bash
        uv sync
        ```

## Setup

### Starting `ccg`

To start `ccg`, do the following:
1. Export your codebook(s) as `ccg`-formatted CSV file(s):
    > **Note:**
    > `ccg` requires the following CSV format:
    > ```csv
    > participant,codes
    > <name>,<code1>|<code2>|...|<codeN>
    > ```

    > **Caution:**
    > Do not include sensitive data in codebook filenames. Unencrypted file names might be saved.
    - **Collaborators-only**:
        > **Note:**
        > A formatted version of the FMHWB codebook is available in Google Drive.
        - Open IRB-protected Google Drive
        - Open `6 Analysis - Only De-Identified` 
        - Open `2025 Faculty Interviews`
        - Download `full_codebook.csv`
    - Move your codebook(s) into `~/Documents/ccg/`

2. Start `docker`:
    > **Note:**
    > Depending on your platform and installation, `docker` might already be started.
    - **Windows-only**:
        - Open `Docker Desktop`
    - **MacOS-only**:
        - Open `Docker Desktop`
    - **Ubuntu-only**
        - Open `terminal`
        - Start `docker`: 
            ```bash
            sudo systemctl start docker
            ```

3. Import your codebook(s) into `ccg`:
    > **Note:**
    > Each codebook only needs to be imported once. Imported codebooks are encrypted and saved locally between sessions. They are never stored or shared remotely. After importing, unencrypted codebook files are deleted.

    - Open a terminal:
        - **Windows-only**: Open `powershell`
        - **MacOS-only**: Open `terminal`
        - **Ubuntu-only**: Open `terminal`
    - Navigate to the `ccg` folder:
        ```bash
        cd ~/Documents/ccg/
        ``` 
    - Import the codebooks:
        > **Tip:**
        > Replace `<file> [files ...]` with a space-separated list of codebook file paths. 

        > **Caution:**
        > `ccg` will ask you to create a password. Choose a strong password that you will not forget. Your data cannot be accessed without the password. Your password cannot be recovered. 

        > **Tip:**
        > When you type your password, `ccg` will not display any text. This is normal.

        > **Note:**
        > `ccg` may take several minutes to complete first-time setup. Pass the `--debug` flag to monitor progress. 
        ```bash
        uv run ccg.py import <file> [files ...]
        ```

4. Start `ccg`:
    - Navigate to the `ccg` folder:
        ```bash
        cd ~/Documents/ccg/
        ``` 
    - Start `ccg`:
        ```bash
        uv run ccg.py ui
        ```

5. Login to `ccg`:
    > **Note:**
    > If `xpra` is installed `ccg` will open as a native window. Otherwise, `ccg` will open in the browser.
    - Enter your password into the terminal window

### Stopping `ccg`

To stop `ccg`, do the following:
1. Close the `ccg` application or terminal.
    > **Note:**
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

- Closing the terminal, or ccg crashing or being killed, now stops ccg's containers too: `ccg.py ui` starts a hidden helper process that runs `docker compose down` as soon as ccg.py ends, however it ends. Only a shutdown or logout that also kills the helper can leave them running; then run `docker compose down` in the folder.
- `ccg.py` checks GitHub for a newer version on each run (both `ui` and `import`) and asks before updating with `git pull`; after updating it says to run it again and prints the command. `--no-update` turns the check off. Updating needs git and a `git clone`d folder (not a ZIP download); otherwise, or without internet, it prints a one-line note and starts as usual. Local edits to ccg's files can make the update fail; it then starts the current version.
- `start.py` and `import.py` were merged into one script, `ccg.py`: `python3 ccg.py ui` starts the app and `python3 ccg.py import <file> [file...]` copies files into the running app's encrypted `/data` (on Windows, `py ccg.py …`). Both take `--debug` and `--no-update`, in any position, and share the same update and Docker checks. `import` now fails with "ccg isn't running" if the app isn't started, and its "run again" hints repeat the exact command that was typed. `import` refuses to overwrite a file that's already in `/data` (including two files with the same name in one import); the originals are then kept. A symlinked file is resolved first, so the real file is what gets copied and deleted.

## Writeup TODO:
- README update needed: Setup step 1 describes exporting a ccg-formatted CSV (and downloading `full_codebook.csv` for collaborators). ccg now accepts only an ATLAS.ti project export (`.atlasti`): each coded quotation is a quote and each document a participant.
- negative links (writeup, not meaningful)
- UI writeup

## TODOs:
- discourse analysis? implied causal map
- investigate what negative `sOffset`/`eOffset` values mean in `segmentedTextLoc` (seen: -1, -2; ccg currently reads a negative offset as the start of its segment, i.e. the end of the previous one)
