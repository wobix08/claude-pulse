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

- Windows 10 or 11
- Claude desktop app
- Python 3.10 or newer ([python.org](https://www.python.org/downloads/))

## Install

1. Download or clone this repository to a folder you want to keep it in.
2. Double-click `install.cmd`.

The installer creates a virtual environment, installs the dependencies, adds the hooks to `~/.claude/settings.json` (a backup is saved next to it as `settings.json.claude-pulse.bak`), turns on autostart and starts the bar.

The hooks point to this folder. If you move the folder, just start Claude Pulse once from the new place – it updates the paths itself.

## Use

| Action | What happens |
|---|---|
| Drag the dots | Move the bar to any screen edge, on any monitor. Top and bottom turn it horizontal. |
| Click | Open or close the list |
| Right-click | Mark all as read · wave style and preview · open Claude · **Start with Windows** · **Track Code sessions (hooks)** · quit |

The interface follows your Windows language (German or English).

## Uninstall

Double-click `uninstall.cmd` (removes the hooks and autostart), quit the bar via right-click, then delete this folder and `%USERPROFILE%\.claude-pulse`.

## Files

| File | Purpose |
|---|---|
| `claude_pulse.pyw` | The bar and the list (PySide6) |
| `wellen.py` | The signal waves |
| `quellen.py` | Reads hook data, Windows notifications and the Claude window title |
| `claude_pulse_hook.py` | Called by Claude Code; standard library only |
| `einrichtung.py` | Adds/removes hooks and autostart (`python einrichtung.py install` / `uninstall`) |

State is kept in `%USERPROFILE%\.claude-pulse` – deliberately not in `%APPDATA%`, because the Claude app is packaged and sees its own copy of that folder.

## License

MIT
