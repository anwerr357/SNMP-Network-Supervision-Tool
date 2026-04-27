"""
Modal settings dialog — edit and persist all SNMP parameters.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent_app):
        super().__init__(parent_app)
        self._app    = parent_app
        self._config = parent_app.config
        self._saved  = False

        self.title("Settings")
        self.resizable(False, False)
        self.grab_set()           # modal
        self.transient(parent_app)

        self._apply_colors()
        self._build()
        self._populate()
        self._center()

    # ------------------------------------------------------------------
    # Styling
    # ------------------------------------------------------------------
    def _apply_colors(self):
        c = self._app._colors
        self.configure(bg=c["bg"])
        self._c = c

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build(self):
        c = self._c
        pad = {"padx": 10, "pady": 6}

        # Title
        title_bar = tk.Frame(self, bg=c["panel"])
        title_bar.pack(fill=tk.X)
        tk.Label(title_bar, text="Settings",
                 bg=c["panel"], fg=c["accent"],
                 font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=16, pady=12)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X)

        # Form
        form = tk.Frame(self, bg=c["bg"])
        form.pack(fill=tk.BOTH, padx=24, pady=16)

        def row(label, row_idx):
            tk.Label(form, text=label, bg=c["bg"], fg=c["fg"],
                     font=("Segoe UI", 10)).grid(
                row=row_idx, column=0, sticky="w", pady=6, padx=(0, 16))

        def entry(var, row_idx, width=22):
            e = ttk.Entry(form, textvariable=var, width=width)
            e.grid(row=row_idx, column=1, sticky="we", pady=6)
            return e

        self._subnet_var    = tk.StringVar()
        self._community_var = tk.StringVar()
        self._port_var      = tk.StringVar()
        self._timeout_var   = tk.StringVar()
        self._refresh_var   = tk.StringVar()
        self._workers_var   = tk.StringVar()
        self._outdir_var    = tk.StringVar()

        row("Default Subnet:",           0)
        row("SNMP Community:",           1)
        row("SNMP Port:",                2)
        row("SNMP Timeout (s):",         3)
        row("Auto-refresh Interval (s):", 4)
        row("Scan Workers:",             5)
        row("Default Output Folder:",    6)

        entry(self._subnet_var,    0)
        entry(self._community_var, 1)
        entry(self._port_var,      2, width=8)
        entry(self._timeout_var,   3, width=8)
        entry(self._refresh_var,   4, width=8)
        entry(self._workers_var,   5, width=8)

        outdir_frame = tk.Frame(form, bg=c["bg"])
        outdir_frame.grid(row=6, column=1, sticky="we", pady=6)
        ttk.Entry(outdir_frame, textvariable=self._outdir_var, width=18).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(outdir_frame, text="…",
                   command=self._browse_outdir,
                   width=3).pack(side=tk.LEFT, padx=(4, 0))

        form.columnconfigure(1, weight=1)

        # Hint
        tk.Label(form,
                 text="Changes take effect on the next scan.",
                 bg=c["bg"], fg=c["nosnmp"],
                 font=("Segoe UI", 9, "italic")).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(4, 0))

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X)

        # Buttons
        btn_bar = tk.Frame(self, bg=c["panel"])
        btn_bar.pack(fill=tk.X, padx=16, pady=10)

        ttk.Button(btn_bar, text="Save", command=self._save).pack(
            side=tk.RIGHT, padx=(8, 0))
        ttk.Button(btn_bar, text="Cancel",
                   command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btn_bar, text="Reset to Defaults",
                   command=self._reset).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Data helpers
    # ------------------------------------------------------------------
    def _populate(self):
        self._subnet_var.set(self._config.get("subnet"))
        self._community_var.set(self._config.get("community"))
        self._port_var.set(str(self._config.get("port")))
        self._timeout_var.set(str(self._config.get("snmp_timeout")))
        self._refresh_var.set(str(self._config.get("refresh_interval")))
        self._workers_var.set(str(self._config.get("max_workers")))
        self._outdir_var.set(self._config.get("output_dir"))

    def _browse_outdir(self):
        d = filedialog.askdirectory(
            parent=self,
            initialdir=self._outdir_var.get() or os.path.expanduser("~"),
        )
        if d:
            self._outdir_var.set(d)

    def _save(self):
        port = self._port_var.get().strip()
        timeout = self._timeout_var.get().strip()
        refresh = self._refresh_var.get().strip()
        workers = self._workers_var.get().strip()

        errors = []
        try:
            port_i = int(port)
            assert 1 <= port_i <= 65535
        except (ValueError, AssertionError):
            errors.append("Port must be 1–65535.")
        try:
            int(timeout)
        except ValueError:
            errors.append("Timeout must be an integer.")
        try:
            int(refresh)
        except ValueError:
            errors.append("Refresh interval must be an integer.")
        try:
            w = int(workers)
            assert 1 <= w <= 200
        except (ValueError, AssertionError):
            errors.append("Scan workers must be 1–200.")

        if errors:
            messagebox.showerror("Invalid input", "\n".join(errors), parent=self)
            return

        self._config.update(
            subnet=self._subnet_var.get().strip(),
            community=self._community_var.get().strip(),
            port=int(port),
            snmp_timeout=int(timeout),
            refresh_interval=int(refresh),
            max_workers=int(workers),
            output_dir=self._outdir_var.get().strip(),
        )
        self._config.save()
        self._saved = True

        # Push updated values back to the dashboard toolbar
        dash = self._app.dashboard
        dash._subnet_var.set(self._config["subnet"])
        dash._community_var.set(self._config["community"])
        dash._port_var.set(str(self._config["port"]))
        dash._refresh_var.set(str(self._config["refresh_interval"]))

        # Push output dir to report tab
        self._app.report_tab._dir_var.set(self._config["output_dir"])

        self._app.set_status("Settings saved.")
        self.destroy()

    def _reset(self):
        from config import DEFAULTS
        self._subnet_var.set(DEFAULTS["subnet"])
        self._community_var.set(DEFAULTS["community"])
        self._port_var.set(str(DEFAULTS["port"]))
        self._timeout_var.set(str(DEFAULTS["snmp_timeout"]))
        self._refresh_var.set(str(DEFAULTS["refresh_interval"]))
        self._workers_var.set(str(DEFAULTS["max_workers"]))
        self._outdir_var.set(DEFAULTS["output_dir"])

    def _center(self):
        self.update_idletasks()
        pw = self._app.winfo_x() + self._app.winfo_width()  // 2
        ph = self._app.winfo_y() + self._app.winfo_height() // 2
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{pw - w//2}+{ph - h//2}")
