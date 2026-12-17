"""Finding, grouping, moving and restoring desktop items. No window code here."""
import ctypes
import json
import os
import re
import sys
import time
from pathlib import Path

# ---------- Rules: edit these to change where things go ----------
CATEGORIES = {
    "Apps": {".lnk", ".url", ".exe", ".appref-ms"},
    "Installers": {".msi", ".msix", ".appx", ".msixbundle"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".md", ".odt",
                  ".ppt", ".pptx"},
    "Spreadsheets and data": {".xls", ".xlsx", ".xlsm", ".csv", ".tsv", ".db",
                              ".sqlite", ".sql", ".mdb", ".accdb", ".json", ".xml"},
    "Images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".ico",
               ".heic", ".psd"},
    "Video and audio": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".mp3", ".wav",
                        ".m4a", ".flac"},
    "Code": {".py", ".pyw", ".ipynb", ".html", ".htm", ".css", ".js", ".ts",
             ".bat", ".cmd", ".ps1", ".vbs", ".vbp", ".frm", ".bas", ".java",
             ".c", ".cpp", ".dart", ".twinproj"},
    "Zip files": {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"},
}
OTHER = "Other"
FOLDERS = "Folders"
# An .exe with one of these in its name is an installer, not an app.
INSTALLER_WORDS = re.compile(r"setup|install|ssei|^vs_|redist|update", re.I)
SKIP = {"desktop.ini", "thumbs.db"}
# -----------------------------------------------------------------

SCRIPTS = {".py", ".pyw", ".bat", ".cmd"}
LOG_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "DesktopSorter" / "history.json"


def desktop_path():
    """The real Desktop, including one that OneDrive has relocated."""
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    if os.name == "nt":
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0:
            return Path(buf.value)
    return Path.home() / "Desktop"


class Item:
    def __init__(self, path, is_dir):
        self.path, self.name, self.is_dir = path, path.name, is_dir
        self.category = FOLDERS if is_dir else categorise(path)
        self.ticked = not is_dir
        self.group = None      # items sharing a group always move together
        self.note = ""


def categorise(path):
    ext = path.suffix.lower()
    if ext == ".exe" and INSTALLER_WORDS.search(path.name):
        return "Installers"
    return next((c for c, exts in CATEGORIES.items() if ext in exts), OTHER)


def scan(desktop):
    own = {Path(sys.argv[0]).name.lower(), Path(sys.executable).name.lower()}
    ours = {c.lower() for c in [*CATEGORIES, OTHER, FOLDERS]}
    ours |= {Path(m["to"]).relative_to(desktop).parts[0].lower()
             for batch in load_log() for m in batch["moves"]
             if Path(m["to"]).is_relative_to(desktop)}
    items = []
    with os.scandir(desktop) as entries:
        for e in entries:
            low = e.name.lower()
            if low in SKIP or low in own or low.startswith(("~$", ".")):
                continue
            is_dir = e.is_dir()
            if is_dir and low in ours:
                continue
            items.append(Item(Path(e.path), is_dir))
    link_scripts(items)
    protect_shortcut_targets(items, desktop)
    return sorted(items, key=lambda i: i.name.lower())


def link_scripts(items):
    """Keep a script with the desktop files and folders it opens by name."""
    by_name = {i.name.lower(): i for i in items}
    for script in items:
        if script.is_dir or script.path.suffix.lower() not in SCRIPTS:
            continue
        try:
            if script.path.stat().st_size > 2_000_000:
                continue
            text = script.path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        partners = set()
        for line in text.splitlines():
            names = re.findall(r"""["']([^"'\n]{1,150})["']""", line)
            if script.path.suffix.lower() in {".bat", ".cmd"}:
                names += line.split()
            module = re.match(r"\s*(?:from|import)\s+(\w+)", line)
            if module:
                names.append(module.group(1) + ".py")
            for n in names:
                hit = by_name.get(n.lower())
                if hit and hit is not script and (
                        not hit.is_dir or re.search(r"join\(|Path\(|makedirs|mkdir", line)):
                    partners.add(hit)
        if not partners:
            continue
        members = {script, *partners}
        for m in list(members):
            if m.group:
                members |= set(m.group)
        members = sorted(members, key=lambda i: i.name.lower())
        lead = max((m for m in members if m.path.suffix.lower() in SCRIPTS),
                   key=lambda m: m.path.stat().st_size)
        for m in members:
            m.group = members
            m.category = "Code/" + safe_name(lead.path.stem)
            m.ticked = True
            m.note = "Kept together: these files use each other"


def protect_shortcut_targets(items, desktop):
    """Leave alone anything that a desktop shortcut points at."""
    links = b""
    for i in items:
        if i.path.suffix.lower() == ".lnk":
            try:
                links += i.path.read_bytes().lower()
            except OSError:
                pass
    for i in items:
        target = f"{desktop.name}\\{i.name}".lower()
        if any(target.encode(enc, "ignore") + end in links
               for enc, ends in (("utf-16-le", (b"\0\0", b"\\\0")), ("mbcs" if os.name == "nt" else "latin-1", (b"\0", b"\\")))
               for end in ends):
            for m in i.group or [i]:
                m.ticked = False
            i.note = "A shortcut opens this, so moving it would break the shortcut"


def safe_name(text):
    parts = [re.sub(r'[<>:"|?*\x00-\x1f]', "", p).strip(" .") for p in re.split(r"[\\/]", text)]
    return "/".join(p for p in parts if p)


# ---------- Moving and undoing ----------
def load_log():
    try:
        return json.loads(LOG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_log(log):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(log, indent=1), encoding="utf-8")
    os.replace(tmp, LOG_FILE)


def free_path(path):
    """path itself, or 'name (2).ext' and so on if that name is taken."""
    candidate, n = path, 2
    while os.path.lexists(candidate):
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def make_dirs(folder, created):
    missing = []
    while not folder.exists():
        missing.append(folder)
        folder = folder.parent
    for f in reversed(missing):
        f.mkdir()
        created.append(str(f))


def sort_items(items, desktop):
    log = load_log()
    batch = {"time": time.strftime("%d %b %Y, %H:%M"), "moves": [], "folders": []}
    log.append(batch)
    errors, seen = [], set()
    for item in items:
        if id(item) in seen:
            continue
        unit = item.group or [item]
        seen.update(id(m) for m in unit)
        done = []
        try:
            for m in unit:
                folder = desktop / m.category
                make_dirs(folder, batch["folders"])
                move = {"from": str(m.path), "to": str(free_path(folder / m.name))}
                # Logged first, so even a crash mid-move can be undone.
                batch["moves"].append(move)
                save_log(log)
                try:
                    os.rename(move["from"], move["to"])
                except OSError:
                    batch["moves"].remove(move)
                    raise
                done.append(move)
        except OSError as e:
            errors.append(f"{m.name}: {reason(e)}")
            for move in reversed(done):     # never leave a linked set split
                try:
                    os.rename(move["to"], move["from"])
                    batch["moves"].remove(move)
                except OSError:
                    pass
    remove_empty(batch["folders"])
    if not batch["moves"]:
        log.remove(batch)
    save_log(log)
    return len(batch["moves"]), errors


def undo_last():
    log = load_log()
    batch = log[-1]
    errors, restored = [], 0
    for move in reversed(list(batch["moves"])):
        src, dst = Path(move["to"]), Path(move["from"])
        if not os.path.lexists(src):
            if not os.path.lexists(dst):
                errors.append(f"{dst.name}: no longer where the sorter put it")
            batch["moves"].remove(move)
            continue
        try:
            os.rename(src, free_path(dst))
            batch["moves"].remove(move)
            restored += 1
        except OSError as e:
            errors.append(f"{src.name}: {reason(e)}")
    remove_empty(batch["folders"])
    if not batch["moves"]:
        log.pop()
    save_log(log)
    return restored, errors


def remove_empty(folders):
    for f in sorted(folders, key=len, reverse=True):
        try:
            os.rmdir(f)     # only ever succeeds on an empty folder
        except OSError:
            pass


def reason(e):
    if isinstance(e, PermissionError):
        return "it is open in another program, or Windows blocked the move"
    return e.strerror or str(e)
