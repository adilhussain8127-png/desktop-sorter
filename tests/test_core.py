import os

import pytest

from desktop_sorter import core


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "LOG_FILE", tmp_path / "app" / "history.json")
    folder = tmp_path / "Desktop"
    folder.mkdir()
    return folder


def add(desktop, *names):
    for name in names:
        (desktop / name).write_text(f"content of {name}")


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() if p.is_file() else None
            for p in folder.rglob("*")}


def found(desktop):
    return {i.name: i for i in core.scan(desktop)}


def sort_ticked(desktop):
    return core.sort_items([i for i in core.scan(desktop) if i.ticked], desktop)


@pytest.mark.parametrize("name, category", [
    ("Editor.lnk", "Apps"),
    ("Game.exe", "Apps"),
    ("Editor_Setup_x64.exe", "Installers"),
    ("vs_SSMS.exe", "Installers"),
    ("node.msi", "Installers"),
    ("CV.PDF", "Documents"),
    ("sales.csv", "Spreadsheets and data"),
    ("photo.jpeg", "Images"),
    ("main.py", "Code"),
    ("mystery.xyz", "Other"),
])
def test_categories(desktop, name, category):
    add(desktop, name)
    assert found(desktop)[name].category == category


def test_folders_are_left_alone_by_default(desktop):
    (desktop / "My project").mkdir()
    assert not found(desktop)["My project"].ticked
    assert sort_ticked(desktop) == (0, [])
    assert (desktop / "My project").is_dir()


def test_system_files_are_ignored(desktop):
    add(desktop, "desktop.ini", "~$open.docx")
    assert found(desktop) == {}


def test_sort_then_undo_restores_everything(desktop):
    add(desktop, "a.pdf", "b.png", "c.lnk")
    before = snapshot(desktop)
    assert sort_ticked(desktop) == (3, [])
    assert (desktop / "Documents" / "a.pdf").exists()
    assert core.undo_last() == (3, [])
    assert snapshot(desktop) == before
    assert core.load_log() == []


def test_never_overwrites(desktop):
    (desktop / "Images").mkdir()
    (desktop / "Images" / "a.png").write_text("original")
    add(desktop, "a.png")
    sort_ticked(desktop)
    assert (desktop / "Images" / "a.png").read_text() == "original"
    assert (desktop / "Images" / "a (2).png").read_text() == "content of a.png"


def test_undo_does_not_overwrite_a_newer_file(desktop):
    add(desktop, "a.pdf")
    sort_ticked(desktop)
    (desktop / "a.pdf").write_text("newer")
    core.undo_last()
    assert (desktop / "a.pdf").read_text() == "newer"
    assert (desktop / "a (2).pdf").read_text() == "content of a.pdf"


def linked(desktop):
    (desktop / "receipts").mkdir()
    add(desktop, "shop.db")
    (desktop / "billing.py").write_text(
        'import os\nDB = "shop.db"\nOUT = os.path.join(".", "receipts")\n')


def test_script_moves_with_the_files_it_uses(desktop):
    linked(desktop)
    assert sort_ticked(desktop) == (3, [])
    home = desktop / "Code" / "billing"
    assert {p.name for p in home.iterdir()} == {"billing.py", "shop.db", "receipts"}


def test_linked_files_are_not_split_when_one_is_locked(desktop, monkeypatch):
    linked(desktop)
    before, rename = snapshot(desktop), os.rename

    def locked(src, dst):
        if str(src).endswith("shop.db"):
            raise PermissionError(13, "in use")
        rename(src, dst)

    monkeypatch.setattr(os, "rename", locked)
    moved, errors = sort_ticked(desktop)
    assert moved == 0 and len(errors) == 1
    assert snapshot(desktop) == before


def test_shortcut_target_is_left_alone(desktop):
    add(desktop, "Tool.exe")
    (desktop / "Tool.lnk").write_bytes("C:\\Users\\me\\Desktop\\Tool.exe\0".encode("utf-16-le"))
    assert not found(desktop)["Tool.exe"].ticked


def test_safe_name():
    assert core.safe_name('My: "stuff". ') == "My stuff"
    assert core.safe_name("../../Windows") == "Windows"
