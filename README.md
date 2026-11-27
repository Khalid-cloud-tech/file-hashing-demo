# File Hashing Demo

This project uses Python to calculate a SHA-256 hash for each file in `test_folder`. It reads files in small chunks, so it can handle larger files too.

## Use it safely

Only use this tool on folders you own or have permission to check. Scanning or attacking systems without permission is illegal. This project is for checking your own test folder.

## Run the script

Open PowerShell in the project folder and run:

```powershell
python hash_files.py
```

The script prints a hash next to each file name. If you run it again without changing any files, the hashes should stay the same.

To see what happens when a file changes, edit one character in `test_folder\change_me.txt`, save the file, and run the script again. Its hash should change.

You can also try SHA-1 with:

```powershell
python hash_files.py --algorithm sha1
```

SHA-256 is the default because it is more secure than SHA-1.
