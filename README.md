# Claude Pulse

A slim status bar that sticks to the edge of your screen and tells you when the **Claude desktop app** has something for you: a new message, or a decision that is waiting on you. When nothing is pending, it says so.

> **Unofficial.** Claude Pulse is a community tool. It is not made, endorsed or supported by Anthropic. Claude is a trademark of Anthropic, PBC.

## What it shows

- **Idle** – grey dot, `00`. Nothing is waiting.
- **Message** – cyan, pulsing. A session has a new reply.
- **Decision** – amber, pulsing. Claude asked you a question or needs a permission.
- One small bar per recent session at the bottom.
- When something new arrives, a short **signal wave** runs from the dot about 10 % across the screen (rings, sonar, edge light or shockwave – your choice).

Click the bar to open the list of waiting sessions. The arrow brings Claude to the front, marks the message as read and clears its Windows notification.

## How it knows

| Source | Covers | Detail |
|---|---|---|
| Claude Code **hooks** | Code tab sessions | Knows message vs. decision; clears when you reply or look at the session |
| Windows **notification center** | Chat tab | Messages only; clears when you look at the chat |

Tip: you can turn off Claude's notification *banners* in Windows settings (Settings → System → Notifications → Claude). Keep *"Show notifications in notification center"* on – Claude Pulse reads them from there.

## Requirements

- Windows 10 or 11 (64-bit)
- Claude desktop app

## Install

1. Download `ClaudePulse-<version>-win64.zip` from [Releases](../../releases/latest).
2. Unzip it to a folder you want to keep (for example `Documents\ClaudePulse`). The hooks point to this folder.
3. Start `ClaudePulse.exe`.

On first start it adds its hooks to `~/.claude/settings.json` (a backup is saved next to it as `settings.json.claude-pulse.bak`), turns on autostart and appears at the right edge of your screen.

**Windows SmartScreen** may warn on first start because the exe is not code-signed. Click *More info* → *Run anyway*. If you prefer, run it from source instead (below).

If you move the folder later, start `ClaudePulse.exe` once from the new place – it updates the paths itself.

### From source (optional)

Needs Python 3.10+. Clone the repository and double-click `install.cmd`. It creates a virtual environment, installs the dependencies, registers the hooks and autostart and starts the bar. To build the exe yourself: `pip install pyinstaller` and `pyinstaller ClaudePulse.spec`.

## Use

| Action | What happens |
|---|---|
| Drag the dots | Move the bar to any screen edge, on any monitor. Top and bottom turn it horizontal. |
| Click | Open or close the list |
| Right-click | Mark all as read · wave style and preview · open Claude · **Start with Windows** · **Track Code sessions (hooks)** · **Check for updates** · quit |

The interface follows your Windows language (German or English).

## Updates

Right-click → **Check for updates**. If a newer release exists, Claude Pulse downloads it, replaces its files and restarts. It also checks quietly once a day and then shows *Update available* in the menu – it never updates without you clicking.

## Uninstall

Right-click the bar → **Remove hooks and autostart, then quit**. Then delete the folder and `%USERPROFILE%\.claude-pulse`. (From source: `uninstall.cmd` does the same.)

## Files

| File | Purpose |
|---|---|
| `claude_pulse.pyw` | The bar and the list (PySide6) |
| `wellen.py` | The signal waves |
| `quellen.py` | Reads hook data, Windows notifications and the Claude window title |
| `claude_pulse_hook.py` | Called by Claude Code; standard library only |
| `einrichtung.py` | Adds/removes hooks and autostart (`python einrichtung.py install` / `uninstall`) |
| `aktualisierung.py` | Update check and self-update from GitHub Releases |
| `ClaudePulse.spec` | PyInstaller build: `ClaudePulse.exe` plus the small `claude_pulse_hook.exe` |

State is kept in `%USERPROFILE%\.claude-pulse` – deliberately not in `%APPDATA%`, because the Claude app is packaged and sees its own copy of that folder.

## License

MIT
