"""C270 Fix desktop. Capture is always a user action."""

import os, sys, threading, queue, json, webbrowser, shutil, subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from desktop import runtime
import diagnostics as diag
from virtual import relay

if not sys.stdout:
    sys.stdout = open(os.devnull, "w")
if not sys.stderr:
    sys.stderr = open(os.devnull, "w")
INK = "#132f39"
TEAL = "#006d60"
LIGHT = "#edf5f3"
MUTED = "#506b73"
WHITE = "#ffffff"
FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
PROFILE = runtime.HOME / "profiles.json"


def label(parent, text, size=10, color=INK, bold=False, **kw):
    return tk.Label(
        parent,
        text=text,
        font=(FONT, size, "bold" if bold else "normal"),
        bg=parent["bg"],
        fg=color,
        **kw,
    )


def button(parent, text, cmd, primary=False):
    return tk.Button(
        parent,
        text=text,
        command=cmd,
        relief="flat",
        bd=0,
        padx=15,
        pady=9,
        bg=TEAL if primary else "#e2efed",
        fg=WHITE if primary else INK,
        activebackground="#a2e3d2",
        cursor="hand2",
        font=(FONT, 10, "bold"),
        disabledforeground="#92aaa9",
    )


def candidates(modes, full):
    def key(m):
        size = m["size"]
        return (
            0 if size == "1280x720" else 1 if size == "640x480" else 2,
            0 if m["format"] == "mjpeg" else 1,
            -m["fps"],
        )

    ordered = sorted(modes, key=key)
    if full:
        return ordered
    quick = [
        m
        for m in ordered
        if m["format"] == "mjpeg"
        and (m["size"], m["fps"])
        in [
            ("1280x720", 30),
            ("1280x720", 25),
            ("1280x720", 20),
            ("640x480", 30),
            ("640x480", 25),
        ]
    ]
    return quick or ordered[:5]


def usable(m):
    return (
        m["status"] == "ok"
        and m["format"] == "mjpeg"
        and m["size"] in ("1280x720", "640x480")
        and m["fps"] in (15, 20, 25)
    )


class App:
    def __init__(self, root):
        self.root = root
        root.title("C270 Fix  •  Camera diagnostics")
        root.geometry("960x700")
        root.minsize(850, 640)
        root.configure(bg=LIGHT)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.jobs = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.closing = False
        self.rows = []
        self.profiles = {}
        try:
            self.profiles = json.loads(PROFILE.read_text(encoding="utf-8"))
            if not isinstance(self.profiles, dict):
                self.profiles = {}
        except (OSError, ValueError):
            pass
        top = tk.Frame(root, bg=INK, padx=24, pady=16)
        top.pack(fill="x")
        logo = tk.Canvas(top, width=42, height=42, bg=INK, highlightthickness=0)
        logo.pack(side="left", padx=(0, 12))
        logo.create_oval(2, 2, 40, 40, outline="#67e5c4", width=3)
        logo.create_oval(12, 12, 30, 30, fill="#67e5c4", outline="")
        logo.create_oval(23, 11, 30, 18, fill=WHITE, outline="")
        label(top, "C270 Fix", 18, WHITE, True).pack(side="left")
        label(top, "CAMERA LAB    /    0.3", 9, "#a6ccc9", True).pack(side="right")
        main = tk.Frame(root, bg=LIGHT)
        main.pack(fill="both", expand=True, padx=24, pady=(15, 12))
        bar = tk.Frame(main, bg=LIGHT)
        bar.pack(fill="x", pady=(0, 12))
        self.dev = tk.StringVar()
        self.devices = ttk.Combobox(
            bar, state="readonly", textvariable=self.dev, font=(FONT, 11)
        )
        self.devices.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self.devices.bind("<<ComboboxSelected>>", lambda e: self.reset())
        self.refresh = button(bar, "Refresh", self.discover)
        self.refresh.pack(side="left", padx=(0, 10))
        self.full = tk.BooleanVar()
        self.all = tk.Checkbutton(
            bar,
            variable=self.full,
            text="All modes",
            font=(FONT, 10),
            bg=LIGHT,
            fg=INK,
            activebackground=LIGHT,
        )
        self.all.pack(side="left", padx=(0, 12))
        self.scan = button(bar, "Run diagnostics", self.test, True)
        self.scan.pack(side="left")
        info = tk.Frame(main, bg=WHITE, padx=18, pady=12)
        info.pack(fill="x")
        label(info, "RECOMMENDED MODE", 9, TEAL, True).pack(anchor="w")
        self.rec = label(info, "Run a scan to compare modes", 15, INK, True)
        self.rec.pack(anchor="w")
        self.detail = label(
            info,
            "Quick scan tests up to five modes. No photos or audio are saved.",
            10,
            MUTED,
        )
        self.detail.pack(anchor="w")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            rowheight=33,
            font=(FONT, 10),
            background=WHITE,
            fieldbackground=WHITE,
            borderwidth=0,
            foreground=INK,
        )
        style.map(
            "Treeview",
            background=[("selected", "#c3ebe2")],
            foreground=[("selected", INK)],
        )
        style.configure(
            "Treeview.Heading",
            font=(FONT, 9, "bold"),
            foreground=MUTED,
            background="#dcebe8",
            padding=7,
            borderwidth=0,
        )
        style.configure(
            "Horizontal.TProgressbar",
            background=TEAL,
            troughcolor="#dcebe8",
            borderwidth=0,
        )
        box = tk.Frame(main, bg=WHITE)
        box.pack(fill="both", expand=True, pady=(12, 0))
        cols = ["Resolution", "Format", "Target", "Measured", "Frames", "Result"]
        self.table = ttk.Treeview(
            box, columns=cols, show="headings", height=6, selectmode="browse"
        )
        for c, w in zip(cols, [122, 86, 80, 100, 75, 275]):
            self.table.heading(c, text=c, anchor="w")
            self.table.column(
                c, width=w, minwidth=60, anchor="w", stretch=c == "Result"
            )
        scroll = ttk.Scrollbar(box, command=self.table.yview)
        scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(fill="both", expand=True)
        for tag, color in [("failed", "#ae3a25"), ("ok", TEAL), ("warning", "#905000")]:
            self.table.tag_configure(tag, foreground=color)
        self.progress = ttk.Progressbar(main)
        self.progress.pack(fill="x", pady=(10, 5), ipady=0)
        self.state = label(
            main,
            "Finding cameras…",
            10,
            MUTED,
            anchor="w",
            justify="left",
            wraplength=790,
        )
        self.state.pack(fill="x")
        actions = tk.Frame(main, bg=LIGHT)
        actions.pack(fill="x", pady=(10, 5))
        self.go = button(actions, "Start virtual camera", self.start, True)
        self.cancel = button(actions, "Stop", self.halt)
        self.save = button(actions, "Save profile", self.save_profile)
        self.clear = button(actions, "Reset", self.forget)
        self.export = button(actions, "Export report", self.report)
        for b in [self.go, self.cancel, self.save, self.clear, self.export]:
            b.pack(side="left", padx=(0, 8))
        label(
            main,
            "Windows relay uses OBS Virtual Camera. No firmware or boot settings are changed.",
            9,
            MUTED,
        ).pack(anchor="w")
        self.active = None
        self.ff = runtime.ffmpeg()
        self.controls()
        root.after(70, self.dispatch)
        root.after(180, self.discover)

    def controls(self):
        for widget, enabled in [
            (self.scan, bool(self.dev.get())),
            (self.refresh, True),
            (self.all, True),
            (self.save, bool(self.rows)),
            (self.clear, bool(self.dev.get())),
            (self.export, bool(self.rows)),
            (
                self.go,
                os.name == "nt" and bool(self.active or any(map(usable, self.rows))),
            ),
        ]:
            widget.config(state="normal" if enabled and not self.busy else "disabled")
        self.cancel.config(state="normal" if self.busy else "disabled")
        self.devices.config(state="disabled" if self.busy else "readonly")

    def dispatch(self):
        while not self.jobs.empty():
            fn, args = self.jobs.get()
            fn(*args)
        if self.closing and not self.busy:
            self.root.destroy()
            return
        self.root.after(70, self.dispatch)

    def post(self, fn, *args):
        self.jobs.put((fn, args))

    def job(self, func):
        if self.busy:
            return
        self.busy = True
        self.stop.clear()
        self.controls()

        def execute():
            try:
                func()
            except Exception as e:
                self.post(self.tell, str(e))
            finally:
                self.post(self.finish)

        threading.Thread(target=execute, daemon=True).start()

    def finish(self):
        self.busy = False
        self.controls()
        if self.stop.is_set():
            self.tell("Stopped. Camera released.")

    def tell(self, s):
        self.state.config(text=s)

    def reset(self):
        self.table.delete(*self.table.get_children())
        self.rows = []
        self.progress["value"] = 0
        self.active = self.profiles.get(self.dev.get())
        if self.active and not isinstance(self.active, dict):
            self.active = None
        self.rec.config(
            text=self.description(self.active)
            if self.active
            else "Run a scan to compare modes"
        )
        self.detail.config(
            text="Saved locally for this device."
            if self.active
            else "Quick scan tests up to five modes. No photos or audio are saved."
        )
        self.tell("Ready." if self.dev.get() else "Connect a camera and click Refresh.")
        self.controls()

    def discover(self):
        if not self.ff:
            if os.name != "nt" or not messagebox.askyesno(
                "FFmpeg required",
                "Download a hash-verified FFmpeg executable from the imageio-ffmpeg wheel on PyPI for this user?",
            ):
                self.tell("Install FFmpeg, then reopen the app.")
                return
        self.tell("Checking local video devices…")

        def worker():
            if not self.ff:
                runtime.install("imageio-ffmpeg")
                self.ff = runtime.ffmpeg()
            self.post(
                self.found, [d for d in diag.list_devices(self.ff) if d != relay.OBS]
            )

        self.job(worker)

    def found(self, names):
        self.devices["values"] = names
        preferred = [n for n in names if "c270" in n.lower()]
        self.dev.set(
            self.dev.get()
            if self.dev.get() in names
            else preferred[0]
            if len(preferred) == 1
            else names[0]
            if len(names) == 1
            else ""
        )
        self.reset()
        if names and not self.dev.get():
            self.tell("Select a camera above.")

    def test(self):
        device = self.dev.get()
        full = self.full.get()
        self.reset()
        self.tell("Reading supported modes…")

        def worker():
            modes = candidates(diag.list_modes(device, self.ff), full)
            if not modes:
                raise ValueError(
                    "No compatible MJPEG or YUY2 modes found. Close other camera apps and retry."
                )
            for i, m in enumerate(modes):
                if self.stop.is_set():
                    return
                self.post(
                    self.tell,
                    f"Testing {i + 1} of {len(modes)}   ·   " + self.description(m),
                )
                r = diag.probe(device, **m, seconds=3, ffmpeg=self.ff)
                if self.stop.is_set():
                    return
                self.post(self.add, r, (i + 1) * 100 / len(modes))
                if "busy" in r["issues"]:
                    self.post(
                        self.tell, "Camera busy. Close other camera apps and retry."
                    )
                    return
            self.post(
                self.tell,
                "Scan complete. Select a row to save a mode or start the relay.",
            )

        self.job(worker)

    def description(self, r):
        return f"{r['size'].replace('x', ' × ')}   ·   {r['fps']:g} fps   ·   {r['format'].upper()}"

    def add(self, r, progress):
        self.rows.append(r)
        self.progress["value"] = progress
        self.table.insert(
            "",
            "end",
            iid=str(len(self.rows) - 1),
            tags=(r["status"],),
            values=(
                r["size"],
                r["format"].upper(),
                f"{r['fps']:g}",
                f"{r['measured_fps']:.1f}",
                r["frames"],
                ", ".join(r["issues"]).capitalize() or "Working",
            ),
        )
        best = diag.recommend(self.rows)
        self.rec.config(text=self.description(best) if best else "No clear result yet")
        self.detail.config(
            text="Highest scoring clean mode. Select another working row to override."
            if best
            else "Check lighting and move a hand across the frame during capture."
        )

    def chosen(self, virtual=False):
        if self.table.selection():
            return self.rows[int(self.table.selection()[0])]
        if not self.rows:
            return self.active
        return diag.recommend([r for r in self.rows if not virtual or usable(r)])

    def save_profile(self):
        r = self.chosen()
        if not r or r["status"] != "ok":
            self.tell("Choose a working row first.")
            return
        self.active = r
        self.profiles[self.dev.get()] = r
        self.persist()
        self.tell(
            "Saved on this computer. This profile does not change Windows defaults."
        )

    def persist(self):
        PROFILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROFILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.profiles), encoding="utf-8")
        tmp.replace(PROFILE)

    def forget(self):
        self.profiles.pop(self.dev.get(), None)
        self.persist()
        self.reset()

    def report(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            initialfile="camera-report.json",
            filetypes=[("JSON", "*.json")],
        )
        if path:
            Path(path).write_text(
                json.dumps(
                    dict(results=self.rows, recommended=diag.recommend(self.rows)),
                    indent=2,
                ),
                encoding="utf-8",
            )
            self.tell("Report saved without device names or media.")

    def start(self):
        m = self.chosen(True)
        device = self.dev.get()
        if not m or not usable(m):
            self.tell("Choose working MJPEG 720p or VGA at 25, 20 or 15 fps.")
            return
        if relay.OBS not in relay.list_devices(self.ff):
            if messagebox.askyesno(
                "OBS required",
                "Open the official OBS Studio download page? Install its virtual camera component, then retry.",
            ):
                webbrowser.open("https://obsproject.com/download")
            return
        runtime.load_runtime()
        import importlib.util

        need = [
            n for n in ("numpy", "pyvirtualcam") if importlib.util.find_spec(n) is None
        ]
        if need and not messagebox.askyesno(
            "Relay components",
            "Download verified "
            + ", ".join(need)
            + " wheels from PyPI into your local C270 Fix folder?",
        ):
            return
        self.tell("Starting OBS Virtual Camera…")

        def worker():
            for n in need:
                runtime.install(n)
            runtime.load_runtime()
            importlib.invalidate_caches()
            relay.run(
                device,
                m["size"],
                int(m["fps"]),
                self.ff,
                self.stop,
                ready=lambda s: self.post(
                    self.tell,
                    f"Live   ·   {s} input. Select OBS Virtual Camera in your call. Keep this window open.",
                ),
            )

        self.job(worker)

    def halt(self):
        self.stop.set()
        self.tell("Stopping after the current capture…")

    def close(self):
        if self.busy:
            self.closing = True
            self.halt()
        else:
            self.root.destroy()


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        from desktop.selftest import check
        runtime.HOME.mkdir(exist_ok=True, parents=True)
        result = runtime.HOME / "self-test.txt"
        try:
            check()
        except Exception as error:
            result.write_text(repr(error), encoding="utf-8")
            sys.exit(1)
        result.write_text("PASS 25 changing virtual frames", encoding="utf-8")
        sys.exit(0)
    root = tk.Tk()
    App(root)
    root.mainloop()
