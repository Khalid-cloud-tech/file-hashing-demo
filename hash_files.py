"""A small file integrity monitor for a local test folder."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict

CHUNK_SIZE = 4096
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_FOLDER = PROJECT_DIR / "test_folder"
DEFAULT_BASELINE = PROJECT_DIR / "baseline.json"


def hash_file(path: Path) -> str:
    """Return the SHA-256 digest for a file, reading it in small chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def build_snapshot(folder: Path) -> Dict[str, str]:
    """Map each file's relative path to its SHA-256 digest."""
    if not folder.is_dir():
        raise FileNotFoundError(f"Folder not found: {folder}")

    snapshot = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            relative_path = path.relative_to(folder).as_posix()
            snapshot[relative_path] = hash_file(path)
    return snapshot


def save_baseline(snapshot: Dict[str, str], baseline_path: Path) -> None:
    """Save a snapshot as a readable JSON file."""
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    with baseline_path.open("w", encoding="utf-8") as file:
        json.dump(snapshot, file, indent=2, sort_keys=True)
        file.write("\n")


def load_baseline(baseline_path: Path) -> Dict[str, str]:
    """Load and validate a saved path-to-digest mapping."""
    with baseline_path.open("r", encoding="utf-8") as file:
        baseline = json.load(file)
    if not isinstance(baseline, dict) or not all(
        isinstance(path, str) and isinstance(digest, str)
        for path, digest in baseline.items()
    ):
        raise ValueError(f"Invalid baseline format: {baseline_path}")
    return baseline


def compare_snapshots(baseline: Dict[str, str], current: Dict[str, str]):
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Monitor files in a folder you own or are authorized to check."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    for command in ("baseline", "check"):
        command_parser = commands.add_parser(command)
        command_parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER)
        command_parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)

    args = parser.parse_args()
    try:
        if args.command == "baseline":
            snapshot = build_snapshot(args.folder)
            save_baseline(snapshot, args.baseline)
            print(f"Saved baseline for {len(snapshot)} file(s) to {args.baseline}")
            return 0

        baseline = load_baseline(args.baseline)
        current = build_snapshot(args.folder)
        changes = compare_snapshots(baseline, current)
        print_changes(changes)
        if not any(changes.values()):
            print("No changes detected.")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
