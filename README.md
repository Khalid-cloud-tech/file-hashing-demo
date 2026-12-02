# FileWatch: File Integrity Monitor

FileWatch is a small Python learning project for checking a folder you own. It stores SHA-256 hashes in a baseline, reports added/modified/deleted files, watches for changes, writes timestamped events to a log, and shows those events in a dashboard.

## Safe and ethical use

Only monitor folders you own or have permission to check. Scanning or attacking systems without permission is illegal. This project is configured for its local `test_folder`; it is a learning aid, not a replacement for an organization's approved security monitoring.

## Features

- Hashes files in chunks and includes subfolders.
- Saves and compares a JSON baseline.
- Watches repeatedly, shows terminal alerts, and logs events to `filewatch.log`.
- Reads ignore patterns from `filewatch_config.json` (defaults: `*.tmp` and `.git`).
- Displays event history, totals, and an hourly timeline in a Streamlit dashboard.
- Creates a Markdown or HTML report from the log.

## Setup

Open PowerShell in the project folder and install the dashboard packages:

```powershell
python -m pip install -r requirements.txt
```

Create or refresh the baseline before watching:

```powershell
python hash_files.py baseline
```

## Run the monitor and dashboard

Start the monitor in one PowerShell window:

```powershell
python hash_files.py watch --interval 2
```

Edit, add, or delete a file in `test_folder`. FileWatch prints an alert and writes the event to `filewatch.log`. Press **Ctrl+C** to stop.

Start the dashboard in a second PowerShell window, from the project folder:

```powershell
streamlit run dashboard.py
```

The page shows counts by event type, an hourly timeline, and recent events. Use **Refresh data** after making changes. The report section provides a download button for Markdown or HTML.

## Generate a report from PowerShell

```powershell
python hash_files.py report
python hash_files.py report --format html
```

By default, these create `integrity_report.md` or `integrity_report.html` beside the script. To choose another log or output path:

```powershell
python hash_files.py report --log .\filewatch.log --format markdown --output .\reports\week4.md
```

## Run the tests

```powershell
python -m pytest -q
```

The tests cover snapshots, baseline handling, change comparisons, log parsing, and report content.

## Screenshots

Before sharing the project, add your own screenshots under a `screenshots` folder and embed them here. Useful views are the dashboard with events, a terminal alert, and the generated report. Capture them from your own run so they show your real results.

## What file integrity monitoring does in defence

Defenders can use file integrity monitoring to spot unexpected changes to important configuration files, application files, and other known-good content. An alert gives an analyst a starting point for investigation. It does not explain who changed a file or whether the change is malicious; it works alongside access controls, endpoint monitoring, backups, and incident response.

## Limitations and ways to reduce them

1. **The baseline can be tampered with.** If someone can edit both a monitored file and `baseline.json`, the comparison may not reveal the change. Keep a protected copy of the baseline or store it read-only elsewhere. An HMAC can help only if its secret key is kept separate from the baseline and protected.
2. **The monitor and log are on the same computer.** Someone with enough access could stop the monitor or edit `filewatch.log`. Restrict access to the project and send important logs to a separate, protected system.
3. **Polling can miss a quick change and restore.** The monitor scans every N seconds, so a file changed and restored between scans may go unnoticed. Use a shorter interval or an event-based monitoring service for higher-risk folders.
4. **Ignored paths are not checked.** A file matching an ignore pattern cannot trigger an alert. Keep the ignore list small and review it when the project changes.
5. **A hash difference does not identify the cause.** It shows that bytes differ, not who changed them or whether the change is harmful. Investigate alerts and compare changes with approved updates or trusted copies.
