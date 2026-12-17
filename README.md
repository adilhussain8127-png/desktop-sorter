<img src="docs/icon.png" width="96" alt="Desktop Sorter icon">

# Desktop Sorter

Tidies a cluttered Windows desktop into folders, shows you the plan first, and can undo every sort.

![Desktop Sorter window](docs/screenshot.png)

## Why another file sorter?

Most sorters move files by extension and nothing else. That breaks things: a Python script loses the database it opens, or a shortcut stops working because its program moved. Desktop Sorter checks for both.

- **Keeps linked files together.** It reads your scripts, finds the desktop files and folders they open by name, and moves them as one set. If one file in the set is locked, none of them move.
- **Protects shortcuts.** A program that a desktop shortcut points to is left where it is.
- **Preview first.** Nothing moves until you press Sort. Untick anything, or send it to a different folder.
- **Undo, even after a restart.** Each move is logged before it happens.
- **Never deletes or overwrites.** If a name is taken, the file becomes `name (2)`.
- **Works with OneDrive.** It finds the real Desktop even when OneDrive has relocated it.

## Run it

**With Python 3.10 or newer** (nothing to install):

```
git clone https://github.com/adilhussain8127-png/desktop-sorter.git
cd desktop-sorter
python -m desktop_sorter
```

You can also double-click `Desktop Sorter.pyw`.

**Without Python:** download `DesktopSorter.exe` from [Releases](https://github.com/adilhussain8127-png/desktop-sorter/releases). It isn't code-signed, so Windows may show a warning.

To try it on a made-up desktop instead of your own, run `python demo.py`.

## How it works

| File | Job |
| --- | --- |
| `desktop_sorter/core.py` | Scanning, grouping, moving and undo. No window code, so it can be tested on its own |
| `desktop_sorter/app.py` | The Tkinter window |
| `tests/test_core.py` | Tests for sorting, undo, name clashes, locked files and linked files |

To change where file types go, edit `CATEGORIES` at the top of `core.py`.

## Tests

```
pip install pytest
python -m pytest
```

GitHub Actions runs the tests on Windows for every push to `main`. Pushing a tag such as `v1.0.0` also builds the `.exe` and publishes it as a release.

## Limits

- Links are found by file name in `.py` and `.bat` files. A name built up while the script runs won't be spotted.
- Only shortcuts on the desktop are checked, not ones pinned to the taskbar or Start menu.
- Icons shared by all users of the PC are not touched.

## License

[MIT](LICENSE)
