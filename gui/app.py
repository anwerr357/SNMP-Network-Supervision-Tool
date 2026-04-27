"""
Main application window — Tkinter notebook shell.
Hosts Dashboard, Device Detail, and Reports tabs.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import queue
import time

from config import Config
from gui.dashboard import DashboardTab
from gui.device_view import DeviceDetailTab
from gui.report_view import ReportTab


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.config = Config()

        self.title("SNMP Network Supervisor")
        self.geometry("1100x640")
        self.minsize(900, 520)
        self._apply_theme()

        # Thread-safe queue: workers post (callback, *args) here;
        # the main loop drains it via _process_queue().
        self._queue: queue.Queue = queue.Queue()

        self._build_menu()
        self._build_notebook()
        self._build_statusbar()
        self._bind_shortcuts()

        self.after(100, self._process_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # Theme
    # ------------------------------------------------------------------
    def _apply_theme(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        BG    = "#1e2330"
        PANEL = "#252b3b"
        ACCENT = "#3a7bd5"
        FG    = "#dce1ec"
        ENTRY = "#2e3650"
        SEL   = "#3a7bd5"

        self.configure(bg=BG)
        self._colors = {
            "bg": BG, "panel": PANEL, "accent": ACCENT,
            "fg": FG, "entry": ENTRY, "sel": SEL,
            "up":     "#2ecc71",
            "nosnmp": "#f39c12",
            "down":   "#e74c3c",
        }

        style.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))

        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",
            background=PANEL, foreground=FG, padding=[16, 6], font=("Segoe UI", 10))
        style.map("TNotebook.Tab",
            background=[("selected", ACCENT)],
            foreground=[("selected", "#ffffff")])

        style.configure("TFrame",       background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel",       background=BG,    foreground=FG)
        style.configure("Panel.TLabel", background=PANEL, foreground=FG)
        style.configure("TEntry",
            fieldbackground=ENTRY, foreground=FG, insertcolor=FG, borderwidth=1)

        style.configure("TButton",
            background=ACCENT, foreground="#ffffff",
            borderwidth=0, focusthickness=0,
            font=("Segoe UI", 10, "bold"), padding=[10, 5])
        style.map("TButton",
            background=[("active", "#2563b0"), ("disabled", "#444")])

        style.configure("Danger.TButton", background="#c0392b", foreground="#ffffff")
        style.map("Danger.TButton", background=[("active", "#a93226")])

        style.configure("Treeview",
            background=PANEL, foreground=FG, fieldbackground=PANEL,
            rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading",
            background=ENTRY, foreground=FG,
            font=("Segoe UI", 10, "bold"), relief="flat")
        style.map("Treeview",
            background=[("selected", SEL)],
            foreground=[("selected", "#ffffff")])

        style.configure("TProgressbar", troughcolor=ENTRY, background=ACCENT, thickness=6)
        style.configure("TCombobox",
            fieldbackground=ENTRY, foreground=FG, background=PANEL, selectbackground=SEL)

        style.configure("Status.TLabel",
            background="#161a25", foreground="#8a9ab5", font=("Segoe UI", 9))
        style.configure("Accent.TLabel",
            background=BG, foreground=ACCENT, font=("Segoe UI", 10, "bold"))

    # ------------------------------------------------------------------
    # Menu bar
    # ------------------------------------------------------------------
    def _build_menu(self):
        c = self._colors
        mk = lambda: tk.Menu(None, tearoff=False, bg=c["panel"], fg=c["fg"])

        menubar = tk.Menu(self, bg=c["panel"], fg=c["fg"], tearoff=False)
        self.configure(menu=menubar)

        # File
        file_menu = mk()
        file_menu.add_command(label="Settings…",
                              accelerator="Ctrl+,",
                              command=self._open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Exit",
                              accelerator="Alt+F4",
                              command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        # View
        view_menu = mk()
        view_menu.add_command(label="Dashboard",
                              accelerator="Ctrl+1",
                              command=lambda: self._nb.select(0))
        view_menu.add_command(label="Device Detail",
                              accelerator="Ctrl+2",
                              command=lambda: self._nb.select(1))
        view_menu.add_command(label="Reports",
                              accelerator="Ctrl+3",
                              command=lambda: self._nb.select(2))
        menubar.add_cascade(label="View", menu=view_menu)

        # Actions
        action_menu = mk()
        action_menu.add_command(label="Start Scan",
                                accelerator="F5",
                                command=self._cmd_scan)
        action_menu.add_command(label="Stop Scan",
                                accelerator="Escape",
                                command=self._cmd_stop)
        action_menu.add_separator()
        action_menu.add_command(label="Generate Report",
                                accelerator="Ctrl+G",
                                command=self._cmd_report)
        menubar.add_cascade(label="Actions", menu=action_menu)

        # Help
        help_menu = mk()
        help_menu.add_command(label="Keyboard Shortcuts",
                              command=self._show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

    # ------------------------------------------------------------------
    # Keyboard shortcuts
    # ------------------------------------------------------------------
    def _bind_shortcuts(self):
        self.bind_all("<F5>",        lambda e: self._cmd_scan())
        self.bind_all("<Escape>",    lambda e: self._cmd_stop())
        self.bind_all("<Control-g>", lambda e: self._cmd_report())
        self.bind_all("<Control-comma>", lambda e: self._open_settings())
        self.bind_all("<Control-1>", lambda e: self._nb.select(0))
        self.bind_all("<Control-2>", lambda e: self._nb.select(1))
        self.bind_all("<Control-3>", lambda e: self._nb.select(2))

    def _cmd_scan(self):
        self._nb.select(0)
        self.dashboard._start_scan()

    def _cmd_stop(self):
        self.dashboard._stop_scan()

    def _cmd_report(self):
        self._nb.select(2)
        self.report_tab._generate()

    # ------------------------------------------------------------------
    # Notebook
    # ------------------------------------------------------------------
    def _build_notebook(self):
        self._nb = ttk.Notebook(self)
        self._nb.pack(fill=tk.BOTH, expand=True)

        self.dashboard  = DashboardTab(self._nb, self)
        self.device_tab = DeviceDetailTab(self._nb, self)
        self.report_tab = ReportTab(self._nb, self)

        self._nb.add(self.dashboard,  text="  Dashboard  ")
        self._nb.add(self.device_tab, text="  Device Detail  ")
        self._nb.add(self.report_tab, text="  Reports  ")

        self._nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------
    def _build_statusbar(self):
        bar = tk.Frame(self, bg="#161a25", height=24)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        bar.pack_propagate(False)

        # Shortcut hint on the left
        hint = ttk.Label(bar,
            text="F5 Scan  |  Esc Stop  |  Ctrl+G Report  |  Ctrl+, Settings",
            style="Status.TLabel")
        hint.pack(side=tk.LEFT, padx=10)

        self._status_right = ttk.Label(bar, text="", style="Status.TLabel")
        self._status_right.pack(side=tk.RIGHT, padx=10)

        self._status_center = ttk.Label(bar, text="Ready", style="Status.TLabel")
        self._status_center.pack(side=tk.RIGHT, padx=20)

    def set_status(self, text: str, right: str = ""):
        self._status_center.configure(text=text)
        if right != "":
            self._status_right.configure(text=right)

    def set_status_time(self):
        ts = time.strftime("%H:%M:%S")
        self._status_right.configure(text=f"Last update: {ts}")

    # ------------------------------------------------------------------
    # Thread-safe dispatch
    # ------------------------------------------------------------------
    def post(self, callback, *args):
        """Called from any thread to schedule a GUI update on the main loop."""
        self._queue.put((callback, args))

    def _process_queue(self):
        try:
            while True:
                callback, args = self._queue.get_nowait()
                callback(*args)
        except queue.Empty:
            pass
        self.after(80, self._process_queue)

    # ------------------------------------------------------------------
    # Tab events
    # ------------------------------------------------------------------
    def _on_tab_changed(self, event=None):
        idx = self._nb.index(self._nb.select())
        if idx == 2:
            self.report_tab.refresh_from_dashboard()

    def show_device(self, device):
        self.device_tab.load(device)
        self._nb.select(1)

    # ------------------------------------------------------------------
    # Dialogs
    # ------------------------------------------------------------------
    def _open_settings(self):
        from gui.settings_dialog import SettingsDialog
        SettingsDialog(self)

    def _show_shortcuts(self):
        shortcuts = (
            "F5          Start scan\n"
            "Escape      Stop scan\n"
            "Ctrl+G      Generate report\n"
            "Ctrl+,      Open settings\n"
            "Ctrl+1/2/3  Switch tabs\n"
            "\n"
            "Double-click a device row → Device Detail\n"
            "Right-click a device row  → Context menu"
        )
        messagebox.showinfo("Keyboard Shortcuts", shortcuts)

    def _show_about(self):
        messagebox.showinfo(
            "About",
            "SNMP Network Supervisor\n"
            "Cours Administration et supervision des réseaux\n\n"
            "Python · Tkinter · puresnmp · reportlab · Jinja2",
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def _on_close(self):
        self.dashboard.stop()
        # Persist current toolbar values back to config before exit
        try:
            self.config.update(
                subnet=self.dashboard._subnet_var.get(),
                community=self.dashboard._community_var.get(),
                port=int(self.dashboard._port_var.get() or 161),
                refresh_interval=int(self.dashboard._refresh_var.get() or 30),
                output_dir=self.report_tab._dir_var.get(),
            )
            self.config.save()
        except Exception:
            pass
        self.destroy()
