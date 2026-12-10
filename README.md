# CC Switch

[简体中文](README.zh-CN.md) | English

> Keep multiple Claude Code API configurations and switch between them with one click.

CC Switch is a small desktop utility for [Claude Code](https://claude.com/claude-code).
Save named profiles — API base URL, token, models and any extra `ANTHROPIC_*` /
`CLAUDE_CODE_*` environment variables — then write the selected profile into
`~/.claude/settings.json` with one click. The previous settings are backed up first.

It uses **Tkinter only**, so there are no third-party runtime dependencies and the
same code runs on Windows, Linux and macOS.

## Download (no Python required)

Prebuilt packages are published on the [Releases](https://github.com/qing1-coder/cc-switch-tk/releases) page:

| System | File | How to install |
|--------|------|----------------|
| Windows 10/11 x64 | `CC-Switch-<version>-Setup.exe` | Double-click and follow the wizard. Desktop and Start-menu shortcuts are created. |
| Windows (portable) | `CC-Switch-<version>-portable.exe` | Double-click; nothing is installed. |
| Linux x86_64 | `CC-Switch-<version>-x86_64.AppImage` / `cc-switch-tk_<version>_amd64.deb` | AppImage: make it executable and double-click. deb: double-click, or `sudo apt install ./cc-switch-tk_*.deb`. |
| Linux arm64 | `cc-switch-tk_<version>_arm64.deb` / `CC-Switch-<version>-aarch64-portable.tar.gz` | Double-click the deb, or extract the tarball and run `cc-switch/cc-switch`. |

- Windows builds are unsigned, so SmartScreen may show "Windows protected your PC":
  click **More info → Run anyway**.
- Some distributions need FUSE for AppImage. If it does not start, run
  `./CC-Switch-*.AppImage --appimage-extract-and-run`.
- These packages bundle Python and Tkinter; you do **not** need to install Python.
- Linux packages are built against Ubuntu 20.04 (glibc 2.31) for compatibility
  with Kylin V10, Debian 11, RHEL 9 and newer, and are published for both
  **x86_64** and **aarch64/arm64**. AppImage is x86_64-only; arm64 users should
  use the `.deb` or the portable tarball.

## Features

- **Named profiles** — keep DeepSeek, an internal gateway, a proxy, … side by side.
- **Safe switching** — only `ANTHROPIC_*` and `CLAUDE_CODE_*` keys are replaced;
  `PATH`, `NODE_PATH` and anything else in `settings.json` is preserved.
- **Automatic backups** — every switch copies the old settings to
  `~/.claude/backups/cc-switch/` (latest 50 kept) and the folder is one click away.
- **Connectivity test** — sends a one-token request to the configured endpoint,
  displays HTTP status and round-trip latency, and retries with
  `Authorization: Bearer` when the gateway expects it.
- **Import current** — turn whatever is in `settings.json` right now into a profile.
- **CLI included** — `cc-switch --list / --current / --apply / --test`.
- **No telemetry** — the only network request is the connectivity test you trigger.

## Requirements

- Python 3.8 or newer
- Tkinter (bundled with the official Windows/macOS installers)

On Debian / Ubuntu / Kylin:

```bash
sudo apt install python3 python3-tk
```

On Fedora / openEuler:

```bash
sudo dnf install python3 python3-tkinter
```

## Install from source

### Linux

```bash
git clone https://github.com/qing1-coder/cc-switch-tk.git
cd cc-switch-tk
./scripts/install.sh
cc-switch
```

The installer copies the program to `~/.local/share/cc-switch`, creates the
`cc-switch` command in `~/.local/bin`, and adds an application-menu entry and a
desktop icon. It never touches your existing profiles.

### Windows

1. Install Python 3.8+ from [python.org](https://www.python.org/downloads/) and
   tick **Add python.exe to PATH**.
2. Clone or download this repository.
3. Run `scripts\install-windows.bat`.

This copies the program to `%LOCALAPPDATA%\cc-switch`, creates desktop and
Start-menu shortcuts, and adds the folder to your user `PATH` so `cc-switch`
works in a new terminal.

### From source (any OS)

```bash
git clone https://github.com/qing1-coder/cc-switch-tk.git
cd cc-switch-tk
python3 -m cc_switch            # GUI
python3 -m cc_switch --list     # CLI
```

## Usage

The window lists all profiles. Click one to inspect it; click **Apply & switch**
(top right) to actually write it to `settings.json`. Changes in the form are
saved when you press **Save changes**, run a test, switch profiles, or apply.

Only newly started Claude Code sessions pick up the new configuration.

### Command line

```text
cc-switch --list                     List profiles (* = active)
cc-switch --current                  Show the active configuration
cc-switch --apply "DeepSeek"         Switch by name or ID
cc-switch --test "DeepSeek" [model]  Test connectivity and latency
cc-switch                            Launch the GUI
```

## Files

| Item | Linux | Windows | macOS |
|------|-------|---------|-------|
| `settings.json` | `~/.claude/settings.json` (or `$CLAUDE_CONFIG_DIR/settings.json`) | `%USERPROFILE%\.claude\settings.json` | `~/.claude/settings.json` |
| Profiles | `$XDG_CONFIG_HOME/cc-switch/profiles.json` | `%APPDATA%\cc-switch\profiles.json` | `~/Library/Application Support/cc-switch/profiles.json` |
| Backups | `~/.claude/backups/cc-switch/` | `%USERPROFILE%\.claude\backups\cc-switch\` | `~/.claude/backups/cc-switch/` |

`CC_SWITCH_CONFIG_DIR` overrides the profile directory; `CLAUDE_CONFIG_DIR`
overrides the Claude Code directory (same variable Claude Code itself uses).

## How switching works

A profile stores an `env` map plus an optional top-level `model`. When applied:

1. Old `ANTHROPIC_*` / `CLAUDE_CODE_*` keys in `settings.json` are removed.
2. Non-empty keys from the profile are written in their place.
3. Every other environment variable and every other top-level key is left alone.
4. The profile's `model`, if non-empty, replaces `settings.model`.
5. The old `settings.json` is backed up first; the new one is written atomically.

## Security

- API tokens are stored **in plain text** in `profiles.json` and
  `settings.json`. On POSIX systems the files are created with mode `600`;
  Windows has no equivalent mode bit, so protect your user account.
- Never commit `profiles.json` or `settings.json` to a repository.
- The connectivity test sends a minimal request (`max_tokens: 1`) to the endpoint
  you configured. Nothing else leaves your machine.

## Development

```bash
python3 -m unittest discover -s tests -v
```

GUI tests need a display. On headless Linux:

```bash
xvfb-run -a python3 -m unittest discover -s tests -v
```

Build the standalone packages locally (PyInstaller; AppImage needs network access
to fetch `appimagetool`):

```bash
bash packaging/linux/build.sh 2.0.0          # Linux: AppImage + .deb
powershell -File packaging/windows/build.ps1 -Version 2.0.0   # Windows: exe + Setup
```

Regenerate the icon (requires Pillow):

```bash
python3 scripts/generate_icon.py
```

Project layout:

```text
cc_switch/
  core.py           Profiles, settings merge, backups, connectivity test
  cli.py            Command-line interface
  gui.py            Tkinter UI
  platform_utils.py Open files/folders per platform
  assets/           Icon files
scripts/            Installers and icon generator
tests/              unit + GUI smoke tests
```

Pull requests are welcome, especially Windows testing and UI translations.

## License

[MIT](LICENSE)