# discord-time-guard

A Windows tray application that restricts Discord to specific time slots.
Outside of allowed hours, Discord.exe is automatically killed.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Features

- Automatically kills Discord.exe outside of configured time slots
- System tray icon shows current status at a glance
- Pause the guard temporarily (manual or timer-based: 1h / 2h / 4h)
- GUI settings window to manage allowed time slots
- Auto-start via Windows Task Scheduler

---

## Requirements

- Windows 10 / 11
- Python 3.11+

---

## Installation

**1. Clone the repository**

```bash
git clone https://github.com/cushion1865/discord-time-guard.git
cd discord-time-guard
```

**2. Install dependencies**

```bash
pip install -r requirements.txt
```

---

## Usage

**Start the guard manually**

```bash
# With console window (for debugging)
python discord_guard.py

# Without console window
pythonw discord_guard.py
```

A tray icon will appear in the taskbar.
Right-click the icon to access the menu.

---

## Tray Icon

| Color | Status |
|---|---|
| Green | Guard active — monitoring Discord |
| Blue  | Inside allowed time slot — Discord is free to use |
| Red   | Guard paused |

**Right-click menu:**

- **Pause (manual)** — suspend the guard until manually resumed
- **Pause with timer** — suspend for 1 / 2 / 4 hours
- **Resume** — re-enable the guard immediately
- **Open Settings** — edit allowed time slots via GUI
- **Show Status** — display current configuration
- **Exit** — stop the guard

---

## Configuration

Allowed time slots are stored in `config.json`:

```json
{
  "guard": {
    "allowed_times": [
      { "start": "12:00", "end": "12:30" },
      { "start": "20:00", "end": "21:00" }
    ]
  }
}
```

You can also edit this from the tray icon → **Open Settings**.

---

## Auto-start on Login (Task Scheduler)

Run the following in an **Administrator PowerShell**:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_autostart.ps1
```

This registers a Task Scheduler task named `DiscordGuard` that launches the guard automatically at logon with elevated privileges.

**To remove the task:**

```powershell
Unregister-ScheduledTask -TaskName "DiscordGuard" -Confirm:$false
```

---

## License

MIT
