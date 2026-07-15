import os
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# add more extensions here if jellyfin ever complains about a format it doesn't like
VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"
}

# matches folder names like "Season 1", "S01", "season01" etc
SEASON_FOLDER_RE = re.compile(r"^s(?:eason)?\s*0*(\d+)$", re.IGNORECASE)

# this is the good one - catches proper S01E02 style tags in filenames
SEASON_EPISODE_TAG_RE = re.compile(r"[Ss]0*(\d+)[._\- ]?[Ee]0*(\d+)")

# fallback patterns for when files DON'T have a nice SxxExx tag
# ordered from most specific to "just grab literally any number lol"
EPISODE_PATTERNS = [
    re.compile(r"episode\s*0*(\d+)", re.IGNORECASE),
    re.compile(r"\bep\s*0*(\d+)", re.IGNORECASE),
    re.compile(r"\be0*(\d+)\b", re.IGNORECASE),
    re.compile(r"[-_ ]0*(\d+)[-_ .]"),
    re.compile(r"(\d+)"),  # last resort, basically "please just find a number"
]


def find_season_episode_tag(filename: str):
    # strip extension first so numbers in ".mp4" don't confuse anything
    stem = os.path.splitext(filename)[0]
    m = SEASON_EPISODE_TAG_RE.search(stem)
    if m:
        try:
            return int(m.group(1)), int(m.group(2))
        except ValueError:
            # shouldn't really happen since the regex only grabs digits, but just in case
            return None
    return None


def find_season_number(folder_name: str):
    # only matches if the WHOLE folder name looks like a season folder
    m = SEASON_FOLDER_RE.match(folder_name.strip())
    if m:
        return int(m.group(1))
    return None


def find_episode_number(filename: str):
    # try each pattern in order until one sticks, first match wins
    stem = os.path.splitext(filename)[0]
    for pattern in EPISODE_PATTERNS:
        m = pattern.search(stem)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                continue  # weird edge case, just move on to next pattern
    return None


class RenamerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Jellyfin Episode Renamer")
        self.geometry("900x560")
        self.minsize(760, 440)  # don't let people shrink it into an unusable mess

        self.root_folder = tk.StringVar()
        self.show_name = tk.StringVar()
        self.plan = []  # this holds all the rename info, basically the source of truth

        self._build_ui()

    def _build_ui(self):
        # top section - folder picker + show name
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Show folder:").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(top, textvariable=self.root_folder, width=60)
        entry.grid(row=0, column=1, sticky="we", padx=6)
        ttk.Button(top, text="Browse...", command=self.browse_folder).grid(row=0, column=2)

        ttk.Label(top, text="Show name (used in new filenames):").grid(row=1, column=0, sticky="w", pady=(8, 0))
        name_entry = ttk.Entry(top, textvariable=self.show_name, width=60)
        name_entry.grid(row=1, column=1, sticky="we", padx=6, pady=(8, 0))
        ttk.Button(top, text="Rescan", command=self.scan).grid(row=1, column=2, pady=(8, 0))

        top.columnconfigure(1, weight=1)  # let the entry stretch, not the buttons

        # middle section - the big table showing what's gonna get renamed
        mid = ttk.Frame(self, padding=(10, 0))
        mid.pack(fill="both", expand=True)

        columns = ("include", "season", "episode", "old", "new")
        self.tree = ttk.Treeview(mid, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("include", text="Use")
        self.tree.heading("season", text="Season")
        self.tree.heading("episode", text="Ep")
        self.tree.heading("old", text="Current filename")
        self.tree.heading("new", text="New filename")

        # widths are just eyeballed, tweak if stuff looks cramped
        self.tree.column("include", width=50, anchor="center")
        self.tree.column("season", width=60, anchor="center")
        self.tree.column("episode", width=50, anchor="center")
        self.tree.column("old", width=340)
        self.tree.column("new", width=340)

        vsb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # double click a row to include/exclude it, way easier than checkboxes in a treeview
        self.tree.bind("<Double-1>", self.toggle_row)

        # bottom section - status text + action buttons
        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")

        self.status_var = tk.StringVar(value="Pick a show folder to begin.")
        ttk.Label(bottom, textvariable=self.status_var).pack(side="left")

        ttk.Button(bottom, text="Rename Files", command=self.do_rename).pack(side="right")
        ttk.Button(bottom, text="Toggle All", command=self.toggle_all).pack(side="right", padx=6)

    def browse_folder(self):
        folder = filedialog.askdirectory(title="Select the show's root folder")
        if not folder:
            return  # user hit cancel, nothing to do
        self.root_folder.set(folder)
        if not self.show_name.get():
            # auto-fill the show name from the folder name so people don't have to type it
            self.show_name.set(os.path.basename(os.path.normpath(folder)))
        self.scan()

    def scan(self):
        root = self.root_folder.get().strip()
        if not root or not os.path.isdir(root):
            messagebox.showwarning("No folder", "Please select a valid show folder first.")
            return

        show = self.show_name.get().strip() or os.path.basename(os.path.normpath(root))

        # wipe everything and start fresh each time we scan
        self.plan.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)

        # figure out if we're dealing with Season 1 / Season 2 subfolders or just one flat folder
        season_dirs = []
        for entry in sorted(os.listdir(root)):
            full = os.path.join(root, entry)
            if os.path.isdir(full):
                season_num = find_season_number(entry)
                if season_num is not None:
                    season_dirs.append((season_num, full))

        if not season_dirs:
            # no season folders found, just treat the root itself as "season 1"
            season_dirs = [(1, root)]

        row_id = 0
        unmatched = 0
        for season_num, season_path in sorted(season_dirs, key=lambda x: x[0]):
            for fname in sorted(os.listdir(season_path)):
                full_path = os.path.join(season_path, fname)
                if not os.path.isfile(full_path):
                    continue
                ext = os.path.splitext(fname)[1].lower()
                if ext not in VIDEO_EXTENSIONS:
                    continue  # skip subtitles, nfo files, random junk, whatever

                # prefer an explicit SxxExx tag if the filename has one, it's way more reliable
                tag = find_season_episode_tag(fname)
                if tag is not None:
                    effective_season, ep_num = tag
                else:
                    effective_season = season_num
                    ep_num = find_episode_number(fname)

                if ep_num is None:
                    unmatched += 1
                    new_name = None  # can't build a name without an episode number, leave it be
                else:
                    new_name = f"{show} S{effective_season:02d}E{ep_num:02d}{ext}"

                # only pre-check the box if we actually figured out a new name
                include_var = tk.BooleanVar(value=new_name is not None)
                record = {
                    "old_path": full_path,
                    "old_name": fname,
                    "new_name": new_name,
                    "season": effective_season if ep_num is not None else season_num,
                    "episode": ep_num,
                    "include": include_var,
                    "row_id": str(row_id),
                }
                self.plan.append(record)

                display_new = new_name if new_name else "(couldn't detect episode #)"
                mark = "✔" if include_var.get() else "✘"
                self.tree.insert(
                    "", "end", iid=str(row_id),
                    values=(mark, season_num, ep_num if ep_num is not None else "?", fname, display_new)
                )
                row_id += 1

        msg = f"Found {len(self.plan)} video file(s) across {len(season_dirs)} season folder(s)."
        if unmatched:
            msg += f" {unmatched} file(s) had no detectable episode number and are excluded."
        self.status_var.set(msg)

    def toggle_row(self, event):
        # figure out which row got double clicked based on the y coordinate
        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return
        record = self.plan[int(item_id)]
        if record["new_name"] is None:
            return  # nothing to toggle, we never figured out a name for this one anyway
        record["include"].set(not record["include"].get())
        self._refresh_row(item_id)

    def toggle_all(self):
        # if anything's currently off, turn everything on. otherwise turn it all off.
        # basically a "select all" that also works as "deselect all"
        any_off = any(not r["include"].get() for r in self.plan if r["new_name"])
        for r in self.plan:
            if r["new_name"] is not None:
                r["include"].set(any_off)
        for r in self.plan:
            self._refresh_row(r["row_id"])

    def _refresh_row(self, row_id):
        # just repaints one row after its include state changed, nothing fancy
        record = self.plan[int(row_id)]
        mark = "✔" if record["include"].get() else "✘"
        display_new = record["new_name"] if record["new_name"] else "(couldn't detect episode #)"
        self.tree.item(
            row_id,
            values=(mark, record["season"], record["episode"] if record["episode"] is not None else "?",
                     record["old_name"], display_new)
        )

    def do_rename(self):
        to_rename = [r for r in self.plan if r["include"].get() and r["new_name"]]
        if not to_rename:
            messagebox.showinfo("Nothing to do", "No files are selected for renaming.")
            return

        # show a quick preview so people can sanity check before we actually touch anything
        preview = "\n".join(f"{r['old_name']}  ->  {r['new_name']}" for r in to_rename[:15])
        more = f"\n... and {len(to_rename) - 15} more" if len(to_rename) > 15 else ""
        if not messagebox.askyesno(
            "Confirm rename",
            f"About to rename {len(to_rename)} file(s):\n\n{preview}{more}\n\nProceed?"
        ):
            return

        errors = []
        renamed = 0
        for r in to_rename:
            old_path = r["old_path"]
            new_path = os.path.join(os.path.dirname(old_path), r["new_name"])
            # don't clobber an existing file, better to skip than accidentally overwrite something
            if os.path.exists(new_path) and os.path.abspath(new_path) != os.path.abspath(old_path):
                errors.append(f"Skipped '{r['old_name']}' - target already exists.")
                continue
            try:
                os.rename(old_path, new_path)
                renamed += 1
            except OSError as e:
                errors.append(f"Failed to rename '{r['old_name']}': {e}")

        summary = f"Renamed {renamed} file(s)."
        if errors:
            summary += f"\n\n{len(errors)} issue(s):\n" + "\n".join(errors[:10])
        messagebox.showinfo("Done", summary)
        self.scan()  # rescan so the table reflects reality after renaming


def main():
    app = RenamerApp()
    app.mainloop()


if __name__ == "__main__":
    main()