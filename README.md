# FileWatch: File Integrity Monitor

This project checks files in my local `test_folder`. It saves a baseline of SHA-256 hashes, then compares the current files with that baseline to find added, modified, or deleted files. It also checks files in subfolders.

## Use it safely

Only monitor folders you own or have permission to check. Scanning or attacking systems without permission is illegal. This project is for my own test folder.

## Create a baseline

From this project folder, run:

```powershell
python hash_files.py baseline
```

This creates `baseline.json` beside the script. The baseline stores paths relative to `test_folder`, so it can be used if the project folder moves.

## Check for changes

```powershell
python hash_files.py check
```

The script reports added, modified, and deleted files separately. If no files have changed, it says so.

To use a different folder or baseline file, add options after the command:

```powershell
python hash_files.py baseline --folder .\test_folder --baseline .\baseline.json
python hash_files.py check --folder .\test_folder --baseline .\baseline.json
```

## Try it

1. Run the `baseline` command.
2. Run `check` once without changing anything; it should report no changes.
3. Add a file, edit another file, and delete a third file in `test_folder`.
4. Run `check` again and look for each change in its section.

## Run the tests

Install pytest if needed, then run:

```powershell
python -m pip install pytest
python -m pytest -q
```

The tests use temporary folders and cover subfolders, repeatable hashes, saved baselines, and added, modified, and deleted files.
