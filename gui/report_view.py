"""
Reports tab — export device data as HTML, PDF, or CSV.
"""

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from report import generate_html, generate_pdf, generate_csv, default_filename


class ReportTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self._app = app
        self._last_html: str = ""
        self._last_pdf:  str = ""
        self._last_csv:  str = ""
        self._build()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build(self):
        # ---- Settings panel ----
        panel = ttk.Frame(self, style="Panel.TFrame")
        panel.pack(fill=tk.X)

        inner = ttk.Frame(panel, style="Panel.TFrame")
        inner.pack(fill=tk.X, padx=16, pady=14)

        ttk.Label(inner, text="Report Generator",
                  font=("Segoe UI", 13, "bold"),
                  style="Panel.TLabel").grid(
            row=0, column=0, columnspan=5, sticky="w", pady=(0, 12))

        # Output directory
        ttk.Label(inner, text="Output folder:", style="Panel.TLabel").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self._dir_var = tk.StringVar(
            value=self._app.config.get("output_dir", os.path.expanduser("~")))
        dir_entry = ttk.Entry(inner, textvariable=self._dir_var, width=42)
        dir_entry.grid(row=1, column=1, columnspan=2, sticky="we", padx=(0, 6), pady=4)
        ttk.Button(inner, text="Browse…", command=self._browse).grid(
            row=1, column=3, sticky="w", pady=4)

        # Format
        ttk.Label(inner, text="Format:", style="Panel.TLabel").grid(
            row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self._fmt_var = tk.StringVar(value="HTML + PDF + CSV")
        fmt_box = ttk.Combobox(
            inner, textvariable=self._fmt_var, width=18, state="readonly",
            values=["HTML", "PDF", "CSV", "HTML + PDF", "HTML + PDF + CSV"])
        fmt_box.grid(row=2, column=1, sticky="w", pady=4)

        # Subnet label
        ttk.Label(inner, text="Subnet:", style="Panel.TLabel").grid(
            row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        self._subnet_var = tk.StringVar(value="—")
        ttk.Label(inner, textvariable=self._subnet_var, style="Panel.TLabel",
                  font=("Segoe UI", 10, "bold")).grid(
            row=3, column=1, sticky="w", pady=4)

        # Device count
        ttk.Label(inner, text="Devices:", style="Panel.TLabel").grid(
            row=4, column=0, sticky="w", padx=(0, 8), pady=4)
        self._count_var = tk.StringVar(value="0")
        ttk.Label(inner, textvariable=self._count_var, style="Panel.TLabel",
                  font=("Segoe UI", 10, "bold")).grid(
            row=4, column=1, sticky="w", pady=4)

        # Generate button
        btn_row = ttk.Frame(inner, style="Panel.TFrame")
        btn_row.grid(row=5, column=0, columnspan=5, sticky="w", pady=(12, 0))
        self._gen_btn = ttk.Button(btn_row, text="Generate Report  [Ctrl+G]",
                                   command=self._generate)
        self._gen_btn.pack(side=tk.LEFT, padx=(0, 12))
        self._busy_var = tk.StringVar(value="")
        ttk.Label(btn_row, textvariable=self._busy_var,
                  style="Panel.TLabel").pack(side=tk.LEFT)

        inner.columnconfigure(1, weight=1)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X)

        # ---- Output log ----
        log_outer = ttk.Frame(self)
        log_outer.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        ttk.Label(log_outer, text="Generated Files",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        log_frame = ttk.Frame(log_outer)
        log_frame.pack(fill=tk.BOTH, expand=True)

        c = self._app._colors
        self._log = tk.Text(
            log_frame, state=tk.DISABLED, height=10,
            bg=c["panel"], fg=c["fg"],
            font=("Consolas", 10), relief="flat",
            wrap=tk.WORD, insertbackground=c["fg"],
        )
        log_vsb = ttk.Scrollbar(log_frame, orient=tk.VERTICAL,
                                 command=self._log.yview)
        self._log.configure(yscrollcommand=log_vsb.set)
        self._log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self._log.tag_configure("path",    foreground=c["accent"])
        self._log.tag_configure("ok",      foreground=c["up"])
        self._log.tag_configure("err",     foreground=c["down"])
        self._log.tag_configure("heading", foreground=c["fg"],
                                font=("Consolas", 10, "bold"))

        # Action buttons
        actions = ttk.Frame(log_outer)
        actions.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(actions, text="Open HTML",
                   command=lambda: self._open_file(self._last_html)).pack(
            side=tk.LEFT, padx=(0, 6))
        ttk.Button(actions, text="Open PDF",
                   command=lambda: self._open_file(self._last_pdf)).pack(
            side=tk.LEFT, padx=(0, 6))
        ttk.Button(actions, text="Open CSV",
                   command=lambda: self._open_file(self._last_csv)).pack(
            side=tk.LEFT, padx=(0, 6))
        ttk.Separator(actions, orient=tk.VERTICAL).pack(
            side=tk.LEFT, fill=tk.Y, padx=(6, 6))
        ttk.Button(actions, text="Open Folder",
                   command=self._open_folder).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Refresh from dashboard
    # ------------------------------------------------------------------
    def refresh_from_dashboard(self):
        dash = self._app.dashboard
        self._subnet_var.set(dash._subnet_var.get())
        n = len(dash._devices)
        self._count_var.set(f"{n} device{'s' if n != 1 else ''}")

    # ------------------------------------------------------------------
    # File helpers
    # ------------------------------------------------------------------
    def _browse(self):
        d = filedialog.askdirectory(initialdir=self._dir_var.get())
        if d:
            self._dir_var.set(d)

    def _open_file(self, path: str):
        if not path or not os.path.isfile(path):
            messagebox.showinfo("Not found", "File has not been generated yet.")
            return
        import subprocess
        subprocess.Popen(["xdg-open", path])

    def _open_folder(self):
        folder = self._dir_var.get()
        if os.path.isdir(folder):
            import subprocess
            subprocess.Popen(["xdg-open", folder])

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    def _generate(self):
        self.refresh_from_dashboard()

        devices = list(self._app.dashboard._devices.values())
        if not devices:
            messagebox.showwarning("No data",
                                   "No devices found yet. Run a scan first.")
            return

        out_dir = self._dir_var.get().strip()
        if not os.path.isdir(out_dir):
            messagebox.showerror("Bad folder",
                                 f"Output folder does not exist:\n{out_dir}")
            return

        fmt    = self._fmt_var.get()
        subnet = self._app.dashboard._subnet_var.get()

        self._gen_btn.configure(state=tk.DISABLED)
        self._busy_var.set("Generating…")
        self._app.set_status("Generating report…")

        def _worker():
            results   = []
            error     = None
            html_path = pdf_path = csv_path = ""
            try:
                if "HTML" in fmt:
                    html_path = os.path.join(out_dir, default_filename("html"))
                    generate_html(devices, html_path, subnet=subnet)
                    results.append(("html", html_path))

                if "PDF" in fmt:
                    pdf_path = os.path.join(out_dir, default_filename("pdf"))
                    generate_pdf(devices, pdf_path, subnet=subnet)
                    results.append(("pdf", pdf_path))

                if "CSV" in fmt:
                    csv_path = os.path.join(out_dir, default_filename("csv"))
                    generate_csv(devices, csv_path, subnet=subnet)
                    results.append(("csv", csv_path))

            except Exception as exc:
                error = str(exc)

            self._app.post(self._on_done, results, error,
                           html_path, pdf_path, csv_path)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_done(self, results, error, html_path, pdf_path, csv_path):
        self._gen_btn.configure(state=tk.NORMAL)
        self._busy_var.set("")

        if error:
            self._log_write(f"ERROR: {error}\n", "err")
            self._app.set_status("Report generation failed.")
            return

        import time as _t
        ts = _t.strftime("%H:%M:%S")
        self._log_write(f"\n[{ts}] Report generated\n", "heading")

        labels = {"html": "HTML", "pdf": "PDF ", "csv": "CSV "}
        for fmt, path in results:
            self._log_write(f"  {labels.get(fmt, fmt)}  → ", "ok")
            self._log_write(f"{path}\n", "path")

        if html_path: self._last_html = html_path
        if pdf_path:  self._last_pdf  = pdf_path
        if csv_path:  self._last_csv  = csv_path

        self._app.set_status("Report generated successfully.")
        self._app.set_status_time()

    def _log_write(self, text: str, tag: str = ""):
        self._log.configure(state=tk.NORMAL)
        if tag:
            self._log.insert(tk.END, text, tag)
        else:
            self._log.insert(tk.END, text)
        self._log.see(tk.END)
        self._log.configure(state=tk.DISABLED)
