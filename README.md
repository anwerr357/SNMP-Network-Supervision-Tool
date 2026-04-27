# SNMP Network Supervisor

A simple network supervision tool built in Python with a graphical interface, developed for the course *Administration et supervision des réseaux*.

---

## Overview

The tool uses the **SNMP protocol** to query network devices (routers, switches, servers) and display their status in real time. It supports subnet scanning, single-device polling, auto-refresh, and report generation in HTML, PDF, and CSV formats.

---

## Architecture

```
snmp_supervision_python/
├── main.py               # Entry point
├── config.py             # Persistent settings (JSON)
├── snmp_engine.py        # SNMP GET / WALK logic
├── scanner.py            # Ping sweep + SNMP discovery
├── report.py             # HTML / PDF / CSV report generator
└── gui/
    ├── app.py            # Main window, theme, keyboard shortcuts
    ├── dashboard.py      # Device table, scan controls, context menu
    ├── device_view.py    # Per-device detail + interface table
    ├── report_view.py    # Report generation tab
    └── settings_dialog.py# Modal settings dialog
```

---

## How It Works

### 1. SNMP Engine (`snmp_engine.py`)

Wraps the `puresnmp` library (async internally) behind a clean **synchronous API** using `asyncio.run()`. Three public functions cover all use cases:

- `snmp_get(host, oid, ...)` — fetch a single OID value
- `snmp_get_multi(host, oids, ...)` — fetch several OIDs at once
- `snmp_walk(host, oid, ...)` — walk an OID subtree (used for `ifTable`)

All symbolic names (`sysName`, `sysUpTime`, etc.) resolve to raw OID strings via a lookup table. Errors map to typed exceptions (`SNMPTimeout`, `SNMPError`) so the GUI can handle them gracefully without crashing.

### 2. Network Scanner (`scanner.py`)

Two-step discovery per host:

1. **Ping** (via `ping3`) — determines reachability
2. **SNMP GET** on `sysName` — confirms SNMP access and fetches system info

A `ScanSession` runs the discovery over a `ThreadPoolExecutor` (up to 50 workers) in a background thread, streaming results back to the GUI through three callbacks: `on_result`, `on_progress`, and `on_done`. This keeps the interface responsive during a full `/24` scan (254 hosts). Scans can be cancelled mid-run.

Each discovered host is represented by a `DeviceStatus` dataclass that carries its IP, reachability flag, SNMP fields (name, uptime, location, contact, description), and a computed `status_label` ("Up" / "No SNMP" / "Unreachable").

### 3. GUI (`gui/`)

Built with **Tkinter** and `ttk` using the `clam` theme, styled with a custom dark palette.

**Thread safety** is handled by a `queue.Queue`: worker threads call `app.post(callback, *args)` and a repeating `after()` loop drains the queue on the main thread. This is the standard pattern for keeping Tkinter safe from concurrent writes.

| Tab | Role |
|---|---|
| Dashboard | Scan controls, live device table (color-coded rows), context menu, auto-refresh |
| Device Detail | Full system info + interface table (SNMP WALK on `ifTable`) |
| Reports | Generate HTML / PDF / CSV reports, open output files |

**Keyboard shortcuts**: `F5` scan · `Esc` stop · `Ctrl+G` generate report · `Ctrl+,` settings · `Ctrl+1/2/3` switch tabs.

### 4. Report Generator (`report.py`)

Three output formats from the same device list:

- **HTML** — dark-themed page with summary cards and a color-coded device table, rendered with `Jinja2`
- **PDF** — A4 document with summary block and device table, built with `reportlab`
- **CSV** — plain UTF-8 spreadsheet with 8 columns, using the standard library `csv` module

All formats sort devices: Up → No SNMP → Unreachable.

### 5. Persistent Config (`config.py`)

Settings (subnet, community, port, timeout, refresh interval, output folder) are stored in `~/.snmp_supervisor.json` and loaded at startup. The toolbar and settings dialog both read from and write to this file, so parameters are never lost between sessions.

---

## Installation

```bash
pip install -r requirements.txt
python3 main.py
```

**Requirements:** `puresnmp`, `ping3`, `jinja2`, `reportlab`  
**System:** Python 3.10+, Linux/macOS, X11 display (Tkinter)

---

## Usage

1. Enter a subnet (e.g. `192.168.1.0/24`), community string, and port.
2. Click **Scan** (or press `F5`) to discover all devices on the subnet.
3. Double-click or right-click any row to view device details or re-poll it.
4. Switch to the **Reports** tab and click **Generate Report** to export results.
5. Open **File → Settings** (`Ctrl+,`) to change default parameters.

---

## AI Assistance

This project was developed with the assistance of **Claude** (Anthropic) as the primary development tool — used for code generation, debugging, dependency resolution, and architecture decisions throughout all six implementation steps.
# SNMP-Network-Supervision-Tool
