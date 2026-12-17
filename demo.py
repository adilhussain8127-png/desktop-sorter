"""Open Desktop Sorter on a made-up desktop, so you can try it safely."""
import os
import sys
import tempfile
from pathlib import Path

FILES = """Code Editor.lnk|Music Player.lnk|Photo Tool.lnk|editor_setup_x64.exe|database.msi
Budget 2026.xlsx|survey.csv|Project report.pdf|Meeting notes.docx|beach.jpg|logo.png
screen recording.mp4|website.zip|hello.py|index.html""".replace("\n", "|").split("|")


def build(folder):
    desktop = Path(folder) / "Desktop"
    for name in ("My project", "receipts"):
        (desktop / name).mkdir(parents=True)
    for name in FILES:
        (desktop / name).touch()
    (desktop / "shop.db").touch()
    (desktop / "shop_billing.py").write_text(
        'import os\nDB = "shop.db"\nOUT = os.path.join(".", "receipts")\n')
    return desktop


if __name__ == "__main__":
    from desktop_sorter.app import main
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LOCALAPPDATA"] = tmp
        import desktop_sorter.core as core
        core.LOG_FILE = Path(tmp) / "history.json"   # keep your real undo history clean
        sys.argv[1:] = [str(build(tmp))]
        main()
