"""作成者の SNS のリンク（X・Bluesky）を登録する、小さいアプリの画面です（creator_sns.py が読み書きします）。"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable, Iterable

try:
    from . import creator_sns
except ImportError:
    import creator_sns

TEXTS = {
    "ja": {
        "title": "作成者のSNSリンク", "search": "検索", "only": "登録済みだけ表示", "creator": "作成者", "count": "件数", "link": "SNS",
        "loading": "ペイントの作成者を読み取っています…", "loaded": "作成者 {people} 人・登録済み {links} 人", "failed": "作成者を読み取れませんでした：{error}",
        "pick": "一覧から作成者を選んでください。", "input": "XかBlueskyのURL", "hint": "例：https://x.com/名前　https://bsky.app/profile/名前.bsky.social　（@名前 だけなら X とみなします）",
        "is": "{service} の {handle} として登録します。", "unknown": "XかBlueskyのプロフィールのURLを入力してください。", "now": "登録済み：{service} {handle}",
        "save": "登録", "remove": "登録を消す", "open": "ブラウザーで開く", "close": "閉じる", "save_failed": "保存できませんでした：{error}",
    },
    "en": {
        "title": "Creator social links", "search": "Search", "only": "Registered only", "creator": "Creator", "count": "Paints", "link": "Link",
        "loading": "Reading creators from your paints…", "loaded": "{people} creators, {links} registered", "failed": "Could not read creators: {error}",
        "pick": "Select a creator from the list.", "input": "X or Bluesky URL", "hint": "e.g. https://x.com/name   https://bsky.app/profile/name.bsky.social   (@name alone is treated as X)",
        "is": "Will be registered as {service} {handle}.", "unknown": "Enter the URL of an X or Bluesky profile.", "now": "Registered: {service} {handle}",
        "save": "Register", "remove": "Remove", "open": "Open in browser", "close": "Close", "save_failed": "Could not save: {error}",
    },
}


class App:
    def __init__(self, root: tk.Tk, creators: Callable[[], dict[str, int]], report_folders: Iterable[Path], language: str) -> None:
        self.root, self.report_folders = root, [Path(folder) for folder in report_folders]
        self.text = TEXTS.get(language, TEXTS["en"])
        self.groups, self.links, self.counts = creator_sns.load_groups(), creator_sns.load(), {}
        self.selected = ""
        root.title(self.text["title"])
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)
        head = ttk.Frame(frame)
        head.pack(fill="x")
        ttk.Label(head, text=self.text["search"]).pack(side="left")
        self.search = tk.StringVar()
        entry = ttk.Entry(head, textvariable=self.search, width=26)
        entry.pack(side="left", padx=(6, 12))
        self.only = tk.BooleanVar(value=False)
        ttk.Checkbutton(head, text=self.text["only"], variable=self.only, command=self.refresh).pack(side="left")
        table = ttk.Frame(frame)
        table.pack(fill="both", expand=True, pady=8)
        self.table = ttk.Treeview(table, columns=("creator", "count", "link"), show="headings", height=14, selectmode="browse")
        for key, width, anchor in (("creator", 190, "w"), ("count", 60, "e"), ("link", 260, "w")):
            self.table.heading(key, text=self.text[key], anchor=anchor)
            self.table.column(key, width=width, anchor=anchor, stretch=key != "count")
        bar = ttk.Scrollbar(table, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        self.table.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.who = tk.StringVar(value=self.text["pick"])
        ttk.Label(frame, textvariable=self.who).pack(anchor="w")
        line = ttk.Frame(frame)
        line.pack(fill="x", pady=(4, 2))
        ttk.Label(line, text=self.text["input"]).pack(side="left")
        self.url = tk.StringVar()
        self.url_entry = ttk.Entry(line, textvariable=self.url)
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.note = tk.StringVar(value=self.text["hint"])
        ttk.Label(frame, textvariable=self.note, wraplength=520, justify="left").pack(anchor="w")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(10, 0))
        self.save_button = ttk.Button(buttons, text=self.text["save"], command=self.save)
        self.remove_button = ttk.Button(buttons, text=self.text["remove"], command=self.remove)
        self.open_button = ttk.Button(buttons, text=self.text["open"], command=self.open)
        for button in (self.save_button, self.remove_button, self.open_button):
            button.pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text=self.text["close"], command=root.destroy).pack(side="right")
        self.status = tk.StringVar(value=self.text["loading"])
        ttk.Label(frame, textvariable=self.status).pack(anchor="w", pady=(8, 0))
        self.search.trace_add("write", lambda *_: self.refresh())
        self.url.trace_add("write", lambda *_: self.typed())
        self.table.bind("<<TreeviewSelect>>", lambda _event: self.pick())
        self.url_entry.bind("<Return>", lambda _event: self.save())
        self.typed()
        self.results: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, args=(creators,), daemon=True).start()
        root.after(150, self._poll)

    def _read(self, creators: Callable[[], dict[str, int]]) -> None:
        try:
            self.results.put((creators(), None))
        except Exception as exc:  # noqa: BLE001  読めなくても、登録済みの人は直せる
            self.results.put(({}, exc))

    def _poll(self) -> None:
        try:
            self.counts, error = self.results.get_nowait()
        except queue.Empty:
            self.root.after(150, self._poll)
            return
        self.refresh()
        if error is not None:
            self.status.set(self.text["failed"].format(error=error))

    def link_of(self, name: str) -> dict[str, str] | None:
        return creator_sns.find(name, self.links, self.groups)

    def refresh(self) -> None:
        names = sorted({*self.counts, *self.links}, key=lambda name: (-self.counts.get(name, 0), name.casefold(), name))
        needle = self.search.get().strip().casefold()
        self.table.delete(*self.table.get_children())
        self.rows = {}
        for name in names:
            link = self.link_of(name)
            if needle and needle not in name.casefold() or self.only.get() and not link:
                continue
            shown = f"{creator_sns.SERVICE_NAMES[link['service']]}  {link['handle']}" if link else ""
            row = self.table.insert("", "end", values=(name, self.counts.get(name, 0), shown))
            self.rows[row] = name
            if name == self.selected:
                self.table.selection_set(row)
        self.status.set(self.text["loaded"].format(people=len(names), links=sum(1 for name in names if self.link_of(name))))

    def pick(self) -> None:
        chosen = self.table.selection()
        name = self.rows.get(chosen[0], "") if chosen else ""
        if not name or name == self.selected:
            return
        self.selected = name
        self.who.set(name)
        link = self.link_of(name)
        self.url.set(link["url"] if link else "")

    def typed(self) -> None:
        text, link, now = self.url.get().strip(), creator_sns.parse(self.url.get()), self.link_of(self.selected) if self.selected else None
        if not text:
            self.note.set(self.text["hint"])
        elif link is None:
            self.note.set(self.text["unknown"])
        else:
            self.note.set(self.text["now" if link == now else "is"].format(service=creator_sns.SERVICE_NAMES[link["service"]], handle=link["handle"]))
        for button, on in ((self.save_button, self.selected and link and link != now), (self.remove_button, now), (self.open_button, link)):
            button.configure(state="normal" if on else "disabled")

    def _store(self, text: str) -> None:
        try:
            links = creator_sns.register(self.selected, text, creator_sns.load(), self.groups)
            creator_sns.save(links)
            for folder in self.report_folders:
                if any(folder.glob("livery-organizer-for-fh6.html")):
                    creator_sns.write_report_file(folder, links)
        except (OSError, ValueError) as exc:
            messagebox.showerror(self.text["title"], self.text["save_failed"].format(error=exc), parent=self.root)
            return
        self.links = links
        self.refresh()
        self.typed()

    def save(self) -> None:
        if self.selected and creator_sns.parse(self.url.get()):
            self._store(self.url.get())

    def remove(self) -> None:
        if self.selected:
            self._store("")
            self.url.set("")

    def open(self) -> None:
        link = creator_sns.parse(self.url.get())
        if link:
            webbrowser.open_new_tab(link["url"])


def run(creators: Callable[[], dict[str, int]], report_folders: Iterable[Path], *, language: str = "ja", theme: Callable[[tk.Tk], None] | None = None) -> int:
    root = tk.Tk()
    root.withdraw()
    App(root, creators, report_folders, language)
    if theme:
        theme(root)
    root.minsize(560, 460)
    root.deiconify()
    root.mainloop()
    return 0
