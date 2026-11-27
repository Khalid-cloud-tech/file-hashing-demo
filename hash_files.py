import argparse
import hashlib
from pathlib import Path
from typing import Optional

CHUNK_SIZE = 4096


def hash_file(path: Path, algorithm: str = "sha256") -> Optional[str]:
    """Return a file's digest, or None when it cannot be read."""
    digest = hashlib.new(algorithm)
    try:
        with path.open("rb") as file:
            while chunk := file.read(CHUNK_SIZE):
                digest.update(chunk)
    except OSError as exc:
        print(f"Could not read {path}: {exc}")
        return None
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Hash files in your own test folder.")
    parser.add_argument(
        "--folder", type=Path, default=Path(__file__).parent / "test_folder",
        help="folder to scan (default: this project's test_folder)",
    )
    parser.add_argument(
        "--algorithm", choices=("sha256", "sha1"), default="sha256",
        help="hash algorithm (default: sha256)",
    )
    args = parser.parse_args()

    if not args.folder.is_dir():
        print(f"Folder does not exist or is not a directory: {args.folder}")
        return 1

    files = sorted(path for path in args.folder.iterdir() if path.is_file())
    if not files:
        print(f"No files found in {args.folder}")
        return 0

    for path in files:
        result = hash_file(path, args.algorithm)
        if result is not None:
            print(f"{result}  {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
