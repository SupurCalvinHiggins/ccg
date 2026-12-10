# ccg

A (vibe-coded) tool to visualize code co-occurence graphs.

## Overview

Qualitative researchers must construct meaning from large codebooks. These codebooks explicitly note local relationships between codes but leave important global relationships implicit. For example, although code `A`'s description may mention code `B` and code `B`'s description may mention code `C`, code `A`'s description might not mention the indirect relationship with `C` through `B`. A researcher would need to reconstruct the global relationship between `A` and `C` from the local relationships in the codebook.

However, with large codebooks, manually identifying global relationships becomes intractable. If $n$ is the codebook size, the number of potential relationships is at least $2^n - \binom{n}{2}$. With only $30$ codes, there are at least $\approx 10^9$ potential relationships. Of course, very few of these potential relationships are meaningful.

Code co-occurence graphs (CCGs) can help reduce the number of potential relationships by identifying "reasonable" global relationships. CCGs assume two codes are locally related if they co-occur (e.g. a single quote contains both codes) at an elevated rate. These local relationships between codes are used to construct global relationships. CCGs assume that relationships are transitive (i.e. if `A` is related to `B` and `B` is related to `C`, then `A` is related to `C`) and commutative (i.e. if `A` is related to `B`, then `B` is related to `A`). Under these assumptions, potential global relationships can be visualized as an undirected graph. Researchers can then use this graph for exploratory data analysis.

## Prerequisites

To install and use `ccg`, you should be able to:
- Install native applications
- Understand documentation written for technical users
- Navigate the filesystem and run specified commands using a terminal
- Export your data as an `.atlasti` project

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
1. Export your codebook(s) as `.atlasti` project file(s):
    > **Caution:**
    > Do not include sensitive data in codebook filenames. Unencrypted file names might be saved.
    - **`ATLAS.ti Web`-only**:
        - Open your `ATLAS.ti Web` project
        - Click on `Project Settings`
        - Click on `Export Project`
        - Click on `Export for ATLAS.ti Desktop`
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

`ccg` is under active development. I will write a usage guide when `ccg`'s interface stabilizes. For now, reach out to me with any questions!

## Advanced

### Updates

`ccg` applies updates automatically via `git`. `ccg` will not update when the repository contains local changes, or when the `--no-update` flag is provided.

### File Management

Imported files can be exported with the `export <file> [files ...]` subcommand. To access available files for export, use the `list` subcommand. By default, both `import` and `export` subcommands delete the source file. To retain the source file, provide the `--no-delete` flag.

### Debugging

To view logs and track progress, pass the `--debug` flag.

### Backups

Encrypted data is stored in `ccg/encrypted-volume/`. Inside `ccg`, files stored in the `data` folder will persist in `encrypted-volume/`. To make a backup of the encrypted data, copy `encrypted-volume/`.

### Security 

`ccg` is secure against accidental data leakage and unsophisticated attackers. However, several attack vectors exist, including:
1. Supply chain attacks with container escape
2. Local machine access (hot)

Although these attack vectors require significant expertise, frontier AI systems may allow unsophisticated actors to conduct such attacks. Personally, I wouldn't worry about it: at this threat level, ~all of your software is vulnerable.

## Roadmap

### Features

- [ ] Improve performance
- [ ] Define co-occurence with implied causal map (Jeanne: this may be similar to discourse analysis)
- [ ] Handle more QDA file formats. We use `.atlasti` now because it is the only format exported by `ATLAS.ti Web`.

### Non-features

- Negative relationships between links are not meaningful. They require extremely loose thresholds and only undercover interview protocol structure. 

### Bugs

- [ ] In some cases, `ccg.py` usage shows invalid flags. Switch subcommands to subparsers and associate flags with subparsers.
- [ ] Sometimes, the `x` button on the quote menu is not clickable. Either remove the `x` button, or make it work.
- [ ] Isolated codes sometimes become large blue bubbles. These blue bubbles do not disappear when show isolated codes is disabled.
- [ ] `.atlasti` `content` file format sometimes uses negative `sOffset` and/or `eOffset`. Negative offsets are currently interpreted as segment endpoints. The meaning of negative offsets is unclear, but the endpoint interpretation seems to only ignore/retain newlines.

## TODO

- Bugs: the first three entries are fixed, so tick them off. The `x` button on the quote menu was removed; Escape or clicking empty graph space closes the menu.
