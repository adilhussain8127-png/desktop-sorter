"""The Desktop Sorter window."""
import ctypes
import os
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from .core import (CATEGORIES, FOLDERS, OTHER, desktop_path, load_log, reason,
                   safe_name, scan, sort_items, undo_last)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.desktop = desktop_path()
        self.title("Desktop Sorter")
        if os.name == "nt":
            try:
                self.iconbitmap(default=str(Path(__file__).with_name("icon.ico")))
            except tk.TclError:
                pass        # a missing icon should never stop the app
        scale = self.winfo_fpixels("1i") / 96
        self.geometry(f"{int(860 * scale)}x{int(680 * scale)}")
        self.minsize(int(640 * scale), int(420 * scale))
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=10)
        bold = base.copy()
        bold.configure(weight="bold")
        big = base.copy()
        big.configure(size=15, weight="bold")
        style = ttk.Style(self)
        if os.name != "nt":
            style.theme_use("clam")
        style.configure("Treeview", rowheight=int(base.metrics("linespace") * 1.55))
        style.configure("Go.TButton", font=bold, padding=(16, 8))
        style.configure("TButton", padding=(10, 6))

        top = ttk.Frame(self, padding=(18, 16, 18, 8))
        top.pack(fill="x")
        ttk.Label(top, text="Choose what to tidy", font=big).pack(anchor="w")
        ttk.Label(top, text="Ticked items move into the folder shown above them. "
                            "Click a row to tick or untick it.").pack(anchor="w", pady=(4, 0))

        # Packed before the list so that a small window never hides the buttons.
        foot = ttk.Frame(self, padding=(18, 8, 18, 16))
        foot.pack(side="bottom", fill="x")
        self.go = ttk.Button(foot, style="Go.TButton", command=self.sort)
        self.go.pack(side="right")
        self.undo_btn = ttk.Button(foot, text="Undo last sort", command=self.undo)
        self.undo_btn.pack(side="left")
        ttk.Button(foot, text="Refresh", command=self.reload).pack(side="left", padx=8)
        self.status = ttk.Label(foot)
        self.status.pack(side="left", padx=8)

        change = ttk.Frame(self, padding=(18, 8, 18, 0))
        change.pack(side="bottom", fill="x")
        ttk.Label(change, text="Send highlighted rows to:").pack(side="left")
        self.target = ttk.Combobox(change, width=26)
        self.target.pack(side="left", padx=8)
        self.target.bind("<Return>", lambda e: self.change_folder())
        ttk.Button(change, text="Change folder", command=self.change_folder).pack(side="left")
        ttk.Label(change, text="Type a new name to make a new folder", foreground="#666").pack(side="left", padx=10)

        mid = ttk.Frame(self, padding=(18, 4))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=("note",), selectmode="extended")
        self.tree.heading("#0", text="Item", anchor="w")
        self.tree.heading("note", text="Note", anchor="w")
        self.tree.column("#0", width=int(470 * scale))
        self.tree.column("note", width=int(330 * scale))
        bar = ttk.Scrollbar(mid, command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.tag_configure("head", font=bold)
        self.tree.tag_configure("off", foreground="#767676")
        self.tree.bind("<ButtonRelease-1>", self.on_click)
        self.tree.bind("<space>", self.on_space)
        self.reload()

    def reload(self, message=""):
        self.closed = set()
        try:
            self.items = scan(self.desktop)
        except OSError as e:
            self.items = []
            messagebox.showerror("Desktop Sorter", f"Could not read {self.desktop}\n{reason(e)}")
        self.draw()
        self.status.config(text=message)

    def draw(self):
        top = self.tree.yview()[0]
        for row in self.tree.get_children():
            if not self.tree.item(row, "open"):
                self.closed.add(row)
            else:
                self.closed.discard(row)
        self.tree.delete(*self.tree.get_children())
        cats = {}
        for n, i in enumerate(self.items):
            cats.setdefault(i.category, []).append((n, i))
        order = [*CATEGORIES, OTHER]
        rank = lambda c: (c == FOLDERS, order.index(c) if c in order
                          else order.index("Code") + .5 if c.startswith("Code/") else -1, c)
        for cat in sorted(cats, key=rank):
            rows = cats[cat]
            on = sum(i.ticked for _, i in rows)
            box = "☑" if on == len(rows) else "☐" if not on else "◪"
            head = "c:" + cat
            note = "Left where they are unless you tick them" if cat == FOLDERS else ""
            self.tree.insert("", "end", head, text=f"{box}  {cat.replace('/', ' › ')}  ({on} of {len(rows)})",
                             values=(note,), open=head not in self.closed, tags=("head",))
            for n, i in rows:
                self.tree.insert(head, "end", f"i:{n}", text=("☑  " if i.ticked else "☐  ") + i.name,
                                 values=(i.note,), tags=() if i.ticked else ("off",))
        self.tree.yview_moveto(top)
        count = sum(i.ticked for i in self.items)
        self.go.config(text=f"Sort {count} item{'' if count == 1 else 's'}",
                       state="normal" if count else "disabled")
        self.undo_btn.config(state="normal" if load_log() else "disabled")
        self.target.config(values=sorted({*order, *cats} - {FOLDERS}))

    def members(self, rows):
        found = []
        for row in rows:
            if row.startswith("c:"):
                found += [i for i in self.items if i.category == row[2:]]
            else:
                item = self.items[int(row[2:])]
                found += item.group or [item]
        return found

    def toggle(self, rows):
        found = self.members(rows)
        if not found:
            return
        new = not all(i.ticked for i in found)
        for i in found:
            i.ticked = new
        keep = self.tree.selection()
        self.draw()
        self.tree.selection_set([r for r in keep if self.tree.exists(r)])

    def on_click(self, e):
        if e.state & 0x0005:        # Shift or Ctrl: only highlighting rows
            return
        if "indicator" in self.tree.identify_element(e.x, e.y):
            return
        row = self.tree.identify_row(e.y)
        if row and self.tree.identify_region(e.x, e.y) in ("tree", "cell"):
            self.toggle([row])

    def on_space(self, e):
        self.toggle(self.tree.selection())
        return "break"

    def change_folder(self):
        name = safe_name(self.target.get())
        found = self.members(self.tree.selection())
        if not name or not found:
            self.status.config(text="Highlight some rows and pick a folder first")
            return
        first = name.split("/")[0].lower()
        if any(i.name.lower() == first and (not i.is_dir or i in found) for i in self.items):
            self.status.config(text="That name is already used by an item on the desktop")
            return
        for i in found:
            i.category, i.ticked = name, True
        self.draw()
        self.status.config(text="")

    def sort(self):
        chosen = [i for i in self.items if i.ticked]
        moved, errors = sort_items(chosen, self.desktop)
        self.reload(f"Moved {moved} items")
        self.report(errors, "These stayed where they were:")

    def undo(self):
        batch = load_log()[-1]
        if not messagebox.askyesno("Undo last sort", f"Put back {len(batch['moves'])} items sorted on {batch['time']}?"):
            return
        restored, errors = undo_last()
        self.reload(f"Put back {restored} items")
        self.report(errors, "These could not be put back:")

    def report(self, errors, title):
        if errors:
            more = f"\n…and {len(errors) - 12} more" if len(errors) > 12 else ""
            messagebox.showwarning("Desktop Sorter", title + "\n\n" + "\n".join(errors[:12]) + more)


def main():
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            # Gives the app its own taskbar icon instead of Python's.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DesktopSorter")
        except (AttributeError, OSError):
            pass
    App().mainloop()
