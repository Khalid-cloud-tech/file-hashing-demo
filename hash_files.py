"""File integrity checker and continuous monitor for a local test folder."""

import argparse
import fnmatch
import hashlib
import html
import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

CHUNK_SIZE = 4096
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_FOLDER = PROJECT_DIR / "test_folder"
DEFAULT_BASELINE = PROJECT_DIR / "baseline.json"
DEFAULT_CONFIG = PROJECT_DIR / "filewatch_config.json"
DEFAULT_LOG = PROJECT_DIR / "filewatch.log"
DEFAULT_IGNORES = ["*.tmp", ".git"]
LOG_LINE_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:,\d{3})?)\s+"
    r"(?P<level>[A-Z]+)\s+(?P<message>.*)$"
)
CHANGE_PATTERN = re.compile(r"^(Added|Modified|Deleted) file: (.+)$")

Snapshot = Dict[str, str]
ScanError = Tuple[str, OSError]


def hash_file(path: Path) -> str:
    """Return the SHA-256 digest for a file, reading it in small chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def is_ignored(relative_path: str, patterns: Iterable[str]) -> bool:
    """Match ignore patterns against a relative path or any path component."""
    parts = Path(relative_path).parts
    return any(
        fnmatch.fnmatchcase(relative_path, pattern)
        or any(fnmatch.fnmatchcase(part, pattern) for part in parts)
        for pattern in patterns
    )


def scan_folder(folder: Path, ignore_patterns: Iterable[str] = ()) -> Tuple[Snapshot, List[ScanError]]:
    """Return hashes and read errors without stopping when a file is unavailable."""
    folder = folder.resolve()
    if not folder.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder}")

    snapshot: Snapshot = {}
    errors: List[ScanError] = []

    def record_walk_error(error: OSError) -> None:
        location = str(getattr(error, "filename", None) or folder)
        try:
            relative = Path(location).resolve().relative_to(folder).as_posix()
        except (OSError, ValueError):
            relative = "."
        errors.append((relative, error))

    for root, directories, filenames in os.walk(folder, onerror=record_walk_error):
        root_path = Path(root)
        kept_directories = []
        for name in directories:
            relative = (root_path / name).relative_to(folder).as_posix()
            if not is_ignored(relative, ignore_patterns):
                kept_directories.append(name)
        directories[:] = sorted(kept_directories)

        for name in sorted(filenames):
            path = root_path / name
            relative = path.relative_to(folder).as_posix()
            if is_ignored(relative, ignore_patterns):
                continue
            try:
                if path.is_file():
                    snapshot[relative] = hash_file(path)
            except OSError as error:
                errors.append((relative, error))
    return snapshot, errors


def build_snapshot(folder: Path, ignore_patterns: Iterable[str] = ()) -> Snapshot:
    """Build a complete snapshot, raising if any file could not be read."""
    snapshot, errors = scan_folder(folder, ignore_patterns)
    if errors:
        location, error = errors[0]
        raise OSError(f"Could not read {location}: {error}")
    return snapshot


def save_baseline(snapshot: Snapshot, baseline_path: Path) -> None:
    """Save a snapshot as a readable JSON file."""
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    with baseline_path.open("w", encoding="utf-8") as file:
        json.dump(snapshot, file, indent=2, sort_keys=True)
        file.write("\n")


def load_baseline(baseline_path: Path) -> Snapshot:
    """Load and validate a saved path-to-digest mapping."""
    with baseline_path.open("r", encoding="utf-8") as file:
        baseline = json.load(file)
    if not isinstance(baseline, dict) or not all(
        isinstance(path, str) and isinstance(digest, str)
        for path, digest in baseline.items()
    ):
        raise ValueError(f"Invalid baseline format: {baseline_path}")
    return baseline


def load_ignore_patterns(config_path: Path) -> List[str]:
    """Read ignore patterns from JSON, using safe defaults if config is absent."""
    if not config_path.exists():
        return list(DEFAULT_IGNORES)
    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)
    patterns = config.get("ignore_patterns") if isinstance(config, dict) else None
    if not isinstance(patterns, list) or not all(isinstance(item, str) for item in patterns):
        raise ValueError(f"{config_path} must contain an ignore_patterns list of strings")
    return patterns


def compare_snapshots(baseline: Snapshot, current: Snapshot):
    """Return added, modified, and deleted relative file paths."""
    baseline_paths = set(baseline)
    current_paths = set(current)
    added = sorted(current_paths - baseline_paths)
    deleted = sorted(baseline_paths - current_paths)
    modified = sorted(
        path for path in baseline_paths & current_paths
        if baseline[path] != current[path]
    )
    return {"added": added, "modified": modified, "deleted": deleted}


def parse_log(log_path: Path):
    """Parse monitor change and scan-error entries into dashboard rows."""
    events = []
    if not log_path.exists():
        return events
    with log_path.open("r", encoding="utf-8") as file:
        for line in file:
            match = LOG_LINE_PATTERN.match(line.rstrip("\r\n"))
            if not match:
                continue
            message = match.group("message")
            change = CHANGE_PATTERN.match(message)
            if change:
                event_type = change.group(1).lower()
                path = change.group(2)
            elif message.startswith(("Unable to scan ", "Scan failed;")):
                event_type = "error"
                path = message
            else:
                continue
            timestamp_text = match.group("timestamp")
            timestamp_format = "%Y-%m-%d %H:%M:%S,%f" if "," in timestamp_text else "%Y-%m-%d %H:%M:%S"
            events.append({
                "timestamp": datetime.strptime(timestamp_text, timestamp_format),
                "type": event_type,
                "path": path,
                "level": match.group("level"),
                "message": message,
            })
    return events


def render_markdown_report(events) -> str:
    """Create a Markdown integrity report from parsed monitor events."""
    counts = {kind: sum(event["type"] == kind for event in events)
              for kind in ("added", "modified", "deleted", "error")}
    lines = [
        "# FileWatch Integrity Report",
        "",
        f"Generated: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
        "## Summary",
        "",
        f"- Added: {counts['added']}",
        f"- Modified: {counts['modified']}",
        f"- Deleted: {counts['deleted']}",
        f"- Scan errors: {counts['error']}",
        "",
        "## Event history",
        "",
        "| Time | Type | Path / details |",
        "| --- | --- | --- |",
    ]
    for event in events:
        timestamp = event["timestamp"].astimezone().isoformat(timespec="seconds")
        details = event["path"].replace("|", "\\|")
        lines.append(f"| {timestamp} | {event['type'].title()} | {details} |")
    if not events:
        lines.append("| No events | — | No change or scan-error entries were found. |")
    lines.extend([
        "",
        "> This report summarizes events recorded in filewatch.log. It does not prove that a system is secure.",
        "",
    ])
    return "\n".join(lines)


def render_html_report(events) -> str:
    """Create a standalone HTML integrity report from parsed events."""
    counts = {kind: sum(event["type"] == kind for event in events)
              for kind in ("added", "modified", "deleted", "error")}
    rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(event["timestamp"].astimezone().isoformat(timespec="seconds")),
            html.escape(event["type"].title()),
            html.escape(event["path"]),
        )
        for event in events
    )
    if not rows:
        rows = '<tr><td colspan="3">No change or scan-error entries were found.</td></tr>'
    summary = " ".join(f"{kind.title()}: {counts[kind]}" for kind in counts)
    generated = html.escape(datetime.now().astimezone().isoformat(timespec="seconds"))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>FileWatch Integrity Report</title>
<style>body{{font:16px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#172033}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccd3df;padding:.6rem;text-align:left}}th{{background:#edf2f8}}.summary{{padding:1rem;background:#eef6f3;border-radius:.5rem}}</style></head>
<body><h1>FileWatch Integrity Report</h1><p>Generated: {generated}</p>
<p class="summary">{html.escape(summary)}</p>
<h2>Event history</h2><table><thead><tr><th>Time</th><th>Type</th><th>Path / details</th></tr></thead>
<tbody>{rows}</tbody></table>
<p>This report summarizes events recorded in filewatch.log. It does not prove that a system is secure.</p></body></html>"""


def print_changes(changes) -> None:
    """Print the three change categories, including empty categories."""
    for category in ("added", "modified", "deleted"):
        print(f"{category.title()} files:")
        paths = changes[category]
        if paths:
            for path in paths:
                print(f"  {path}")
        else:
            print("  None")


def configure_logging(log_path: Path) -> logging.Logger:
    """Write timestamped monitor activity to a UTF-8 log file."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("filewatch")
    logger.setLevel(logging.INFO)
    for old_handler in logger.handlers[:]:
        old_handler.close()
        logger.removeHandler(old_handler)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def alert(message: str, color: str = "\033[93m") -> None:
    """Print a visible terminal alert using ANSI color codes."""
    print(f"{color}{message}\033[0m", flush=True)


def retain_unreadable(previous: Snapshot, current: Snapshot, errors: List[ScanError]) -> Snapshot:
    """Keep old entries beneath paths that could not be scanned this round."""
    merged = dict(current)
    for failed_path, _error in errors:
        for old_path, old_digest in previous.items():
            if failed_path == "." or old_path == failed_path or old_path.startswith(failed_path.rstrip("/") + "/"):
                merged.setdefault(old_path, old_digest)
    return merged


def watch_folder(folder: Path, baseline_path: Path, config_path: Path,
                 log_path: Path, interval: float) -> int:
    """Compare snapshots continuously until Ctrl+C is pressed."""
    logger = configure_logging(log_path)
    patterns = load_ignore_patterns(config_path)
    previous = load_baseline(baseline_path)
    logger.info("Monitor started folder=%s interval=%s", folder, interval)
    print(f"Watching {folder} every {interval:g} second(s). Press Ctrl+C to stop.", flush=True)

    try:
        while True:
            try:
                current, errors = scan_folder(folder, patterns)
                for location, error in errors:
                    logger.warning("Unable to scan %s: %s", location, error)
                    alert(f"Could not scan {location}: {error}", "\033[91m")

                current = retain_unreadable(previous, current, errors)
                changes = compare_snapshots(previous, current)
                for category in ("added", "modified", "deleted"):
                    for path in changes[category]:
                        label = {"added": "Added", "modified": "Modified", "deleted": "Deleted"}[category]
                        message = f"{label} file: {path}"
                        logger.info("%s", message)
                        alert(message)
                previous = current
            except OSError as error:
                logger.exception("Scan failed; monitor will keep running: %s", error)
                alert(f"Scan failed; will retry: {error}", "\033[91m")
            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("Monitor stopped by user")
        print("\nMonitor stopped.", flush=True)
    finally:
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)
    return 0


def add_common_options(command_parser: argparse.ArgumentParser) -> None:
    command_parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER)
    command_parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    command_parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    command_parser.add_argument("--log", type=Path, default=DEFAULT_LOG)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Monitor files in a folder you own or are authorized to check."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("baseline", "check", "watch"):
        command_parser = commands.add_parser(command)
        add_common_options(command_parser)
        if command == "watch":
            command_parser.add_argument("--interval", type=float, default=2.0)
    report_parser = commands.add_parser("report")
    report_parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    report_parser.add_argument("--format", choices=("markdown", "html"), default="markdown")
    report_parser.add_argument("--output", type=Path, default=None)

    args = parser.parse_args()
    try:
        if args.command == "report":
            events = parse_log(args.log)
            extension = "html" if args.format == "html" else "md"
            output_path = args.output or PROJECT_DIR / f"integrity_report.{extension}"
            content = render_html_report(events) if args.format == "html" else render_markdown_report(events)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(content, encoding="utf-8")
            print(f"Saved {args.format} report with {len(events)} event(s) to {output_path}")
            return 0

        patterns = load_ignore_patterns(args.config)
        if args.command == "baseline":
            snapshot = build_snapshot(args.folder, patterns)
            save_baseline(snapshot, args.baseline)
            print(f"Saved baseline for {len(snapshot)} file(s) to {args.baseline}")
            return 0

        if args.command == "check":
            baseline = load_baseline(args.baseline)
            current = build_snapshot(args.folder, patterns)
            changes = compare_snapshots(baseline, current)
            print_changes(changes)
            if not any(changes.values()):
                print("No changes detected.")
            return 0

        if args.interval <= 0:
            parser.error("--interval must be greater than zero")
        return watch_folder(args.folder, args.baseline, args.config, args.log, args.interval)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
