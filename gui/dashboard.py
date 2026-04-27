"""
Dashboard tab — subnet scan controls + live device table.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

import demo_agent
from scanner import ScanSession, DeviceStatus, poll_device


# Treeview column definitions: (id, header, width, anchor)
_COLUMNS = [
    ("ip",       "IP Address",   130, "w"),
    ("name",     "Device Name",  160, "w"),
    ("status",   "Status",        90, "center"),
    ("uptime",   "Uptime",       140, "w"),
    ("location", "Location",     180, "w"),
    ("descr",    "Description",  220, "w"),
]

_TOOLTIP_DELAY = 600  # ms before tooltip appears


class _Tooltip:
    """Lightweight hover tooltip for any widget."""

    def __init__(self, widget, text: str):
        self._widget = widget
        self._text   = text
        self._win    = None
        self._job    = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide,     add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self._job = self._widget.after(_TOOLTIP_DELAY, self._show)

    def _cancel(self):
        if self._job:
            self._widget.after_cancel(self._job)
            self._job = None

    def _show(self):
        if self._win:
            return
        x = self._widget.winfo_rootx() + 20
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 4
        self._win = tk.Toplevel(self._widget)
        self._win.wm_overrideredirect(True)
        self._win.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(self._win, text=self._text,
                       bg="#2e3650", fg="#dce1ec",
                       font=("Segoe UI", 9),
                       relief="solid", borderwidth=1,
                       padx=6, pady=3)
        lbl.pack()

    def _hide(self, _event=None):
        self._cancel()
        if self._win:
            self._win.destroy()
            self._win = None


class DashboardTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self._app      = app
        self._colors   = app._colors
        self._config   = app.config
        self._session: ScanSession | None = None
        self._refresh_job = None
        self._devices: dict[str, DeviceStatus] = {}
        self._iid_map: dict[str, str] = {}   # ip → treeview item id
        self._scanning = False

        self._build_toolbar()
        self._build_table()
        self._build_progress()
        self._load_config()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_toolbar(self):
        bar = ttk.Frame(self, style="Panel.TFrame")
        bar.pack(fill=tk.X)

        # ── Row 1: scan parameters ────────────────────────────────────
        row1 = ttk.Frame(bar, style="Panel.TFrame")
        row1.pack(fill=tk.X, padx=12, pady=(10, 4))

        # Subnet
        lbl_s = ttk.Label(row1, text="Subnet:", style="Panel.TLabel")
        lbl_s.pack(side=tk.LEFT)
        _Tooltip(lbl_s, "CIDR notation, e.g. 192.168.1.0/24")
        self._subnet_var = tk.StringVar()
        e_subnet = ttk.Entry(row1, textvariable=self._subnet_var, width=18)
        e_subnet.pack(side=tk.LEFT, padx=(4, 16))
        _Tooltip(e_subnet, "Enter the subnet to scan (CIDR)")

        # Community
        lbl_c = ttk.Label(row1, text="Community:", style="Panel.TLabel")
        lbl_c.pack(side=tk.LEFT)
        _Tooltip(lbl_c, "SNMP v2c community string")
        self._community_var = tk.StringVar()
        e_comm = ttk.Entry(row1, textvariable=self._community_var, width=12)
        e_comm.pack(side=tk.LEFT, padx=(4, 16))
        _Tooltip(e_comm, "Usually 'public' for read-only access")

        # Port
        lbl_p = ttk.Label(row1, text="Port:", style="Panel.TLabel")
        lbl_p.pack(side=tk.LEFT)
        _Tooltip(lbl_p, "SNMP UDP port (default 161)")
        self._port_var = tk.StringVar()
        e_port = ttk.Entry(row1, textvariable=self._port_var, width=6)
        e_port.pack(side=tk.LEFT, padx=(4, 16))

        # Auto-refresh
        lbl_r = ttk.Label(row1, text="Auto-refresh:", style="Panel.TLabel")
        lbl_r.pack(side=tk.LEFT)
        _Tooltip(lbl_r, "Seconds between automatic re-polls (0 = disabled)")
        self._refresh_var = tk.StringVar()
        e_ref = ttk.Entry(row1, textvariable=self._refresh_var, width=5)
        e_ref.pack(side=tk.LEFT, padx=(4, 4))
        ttk.Label(row1, text="s", style="Panel.TLabel").pack(side=tk.LEFT, padx=(0, 16))

        # Scan / Stop
        self._scan_btn = ttk.Button(row1, text="Scan  [F5]",
                                    command=self._start_scan)
        self._scan_btn.pack(side=tk.LEFT, padx=(0, 6))
        _Tooltip(self._scan_btn, "Scan the entire subnet (F5)")

        self._stop_btn = ttk.Button(row1, text="Stop  [Esc]",
                                    style="Danger.TButton",
                                    command=self._stop_scan,
                                    state=tk.DISABLED)
        self._stop_btn.pack(side=tk.LEFT, padx=(0, 16))
        _Tooltip(self._stop_btn, "Cancel the running scan (Escape)")

        # Single-IP poll
        ttk.Separator(row1, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 16))
        ttk.Label(row1, text="Single IP:", style="Panel.TLabel").pack(side=tk.LEFT)
        self._single_ip_var = tk.StringVar(value="127.0.0.1")
        e_single = ttk.Entry(row1, textvariable=self._single_ip_var, width=15)
        e_single.pack(side=tk.LEFT, padx=(4, 6))
        _Tooltip(e_single, "Poll one device without a full scan")
        poll_btn = ttk.Button(row1, text="Poll", command=self._poll_single)
        poll_btn.pack(side=tk.LEFT)
        _Tooltip(poll_btn, "Query a single IP immediately")

        # ── Row 2: demo mode banner ───────────────────────────────────
        self._demo_bar = tk.Frame(bar, bg="#1a3a1a", height=30)
        self._demo_bar.pack(fill=tk.X, padx=0, pady=0)
        self._demo_bar.pack_propagate(False)

        # Left: toggle button
        self._demo_var = tk.BooleanVar(value=False)
        self._demo_btn = tk.Checkbutton(
            self._demo_bar,
            text="  Demo Mode",
            variable=self._demo_var,
            command=self._toggle_demo,
            bg="#1a3a1a", fg="#2ecc71",
            selectcolor="#1a3a1a",
            activebackground="#1a3a1a", activeforeground="#2ecc71",
            font=("Segoe UI", 10, "bold"),
            bd=0, relief="flat", cursor="hand2",
        )
        self._demo_btn.pack(side=tk.LEFT, padx=(12, 0), pady=3)

        # Right: explanation label
        self._demo_info = tk.Label(
            self._demo_bar,
            text="Tick to simulate 7 network devices — no real hardware needed",
            bg="#1a3a1a", fg="#57a05a",
            font=("Segoe UI", 9),
        )
        self._demo_info.pack(side=tk.LEFT, padx=(16, 0), pady=3)

        # Far right: hide-unreachable filter (always visible)
        self._hide_unreachable_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            self._demo_bar,
            text="  Hide Unreachable",
            variable=self._hide_unreachable_var,
            command=self._apply_filter,
            bg="#1a3a1a", fg="#8a9ab5",
            selectcolor="#1a3a1a",
            activebackground="#1a3a1a", activeforeground="#8a9ab5",
            font=("Segoe UI", 9),
            bd=0, relief="flat", cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(0, 16), pady=3)

    def _toggle_demo(self):
        if self._demo_var.get():
            demo_agent.enable()
            self._subnet_var.set(demo_agent.subnet())
            self._hide_unreachable_var.set(True)   # auto-hide noise in demo
            # Bright banner
            self._demo_bar.configure(bg="#0d3320")
            self._demo_btn.configure(bg="#0d3320", activebackground="#0d3320")
            self._demo_info.configure(
                bg="#0d3320", fg="#2ecc71",
                text="DEMO ACTIVE — 7 simulated devices ready. Press Scan [F5] to discover them.",
            )
            self._app.set_status("Demo mode ON — press F5 to scan 192.168.1.0/24")
        else:
            demo_agent.disable()
            self._hide_unreachable_var.set(False)  # restore full view
            self._demo_bar.configure(bg="#1a3a1a")
            self._demo_btn.configure(bg="#1a3a1a", activebackground="#1a3a1a")
            self._demo_info.configure(
                bg="#1a3a1a", fg="#57a05a",
                text="Tick to simulate 7 network devices — no real hardware needed",
            )
            self._app.set_status("Demo mode OFF — using real network")
        self._apply_filter()

    def _apply_filter(self):
        """Show or hide rows based on the Hide Unreachable checkbox.

        Uses _iid_map (not get_children) so it can reach both visible and
        already-detached items — detach/reattach is idempotent with try/except.
        """
        hide = self._hide_unreachable_var.get()

        # Detach every known item first (safe to call on already-detached iids)
        for iid in self._iid_map.values():
            try:
                self._tree.detach(iid)
            except tk.TclError:
                pass

        # Reattach items that pass the filter
        for ip, iid in self._iid_map.items():
            device = self._devices.get(ip)
            if hide and device and not device.reachable:
                continue  # leave detached
            try:
                self._tree.reattach(iid, "", tk.END)
            except tk.TclError:
                pass

    def _build_table(self):
        container = ttk.Frame(self)
        container.pack(fill=tk.BOTH, expand=True)

        cols = [c[0] for c in _COLUMNS]
        self._tree = ttk.Treeview(container, columns=cols,
                                   show="headings", selectmode="browse")

        for col_id, header, width, anchor in _COLUMNS:
            self._tree.heading(col_id, text=header,
                               command=lambda c=col_id: self._sort_by(c))
            self._tree.column(col_id, width=width, anchor=anchor, minwidth=60)

        vsb = ttk.Scrollbar(container, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        for tag, color in [("up",    self._colors["up"]),
                            ("nosnmp",self._colors["nosnmp"]),
                            ("down",  self._colors["down"])]:
            self._tree.tag_configure(tag, foreground=color)

        self._tree.bind("<Double-1>",  self._on_row_double_click)
        self._tree.bind("<Return>",    self._on_row_double_click)
        self._tree.bind("<Button-3>",  self._on_right_click)   # context menu

        self._summary_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self._summary_var,
                  style="Panel.TLabel").pack(anchor="w", padx=12, pady=4)

        # Context menu (built once, shown on right-click)
        self._ctx_menu = tk.Menu(self, tearoff=False,
                                  bg=self._colors["panel"],
                                  fg=self._colors["fg"],
                                  activebackground=self._colors["accent"],
                                  activeforeground="#ffffff")
        self._ctx_menu.add_command(label="View Details",   command=self._ctx_view)
        self._ctx_menu.add_command(label="Poll Device",    command=self._ctx_poll)
        self._ctx_menu.add_separator()
        self._ctx_menu.add_command(label="Copy IP",        command=self._ctx_copy_ip)
        self._ctx_menu.add_command(label="Copy Device Name", command=self._ctx_copy_name)

    def _build_progress(self):
        self._prog_frame = ttk.Frame(self)
        self._prog_frame.pack(fill=tk.X, padx=12, pady=(0, 4))
        self._prog_label = ttk.Label(self._prog_frame, text="", style="Panel.TLabel")
        self._prog_label.pack(anchor="w")
        self._prog_bar = ttk.Progressbar(self._prog_frame, mode="determinate", maximum=100)
        self._prog_bar.pack(fill=tk.X)
        self._prog_frame.pack_forget()

    def _load_config(self):
        cfg = self._config
        self._subnet_var.set(cfg.get("subnet",           "192.168.1.0/24"))
        self._community_var.set(cfg.get("community",     "public"))
        self._port_var.set(str(cfg.get("port",           161)))
        self._refresh_var.set(str(cfg.get("refresh_interval", 30)))

    # ------------------------------------------------------------------
    # Scan lifecycle
    # ------------------------------------------------------------------
    def _start_scan(self):
        subnet    = self._subnet_var.get().strip()
        community = self._community_var.get().strip() or "public"
        port_str  = self._port_var.get().strip()

        try:
            port = int(port_str)
            assert 1 <= port <= 65535
        except (ValueError, AssertionError):
            messagebox.showerror("Invalid port",
                                 f"'{port_str}' is not a valid port (1–65535).")
            return

        self._cancel_refresh()
        if self._session and self._session.is_running():
            self._session.cancel()

        self._scanning = True
        self._scan_btn.configure(state=tk.DISABLED)
        self._stop_btn.configure(state=tk.NORMAL)
        self._prog_frame.pack(fill=tk.X, padx=12, pady=(0, 4))
        self._prog_bar["value"] = 0
        self._prog_label.configure(text="")
        self._app.set_status(f"Scanning {subnet} …")

        timeout   = self._config.get("snmp_timeout", 2)
        workers   = self._config.get("max_workers",  50)

        self._session = ScanSession(
            subnet=subnet, community=community, port=port,
            snmp_timeout=timeout, max_workers=workers,
            on_result=self._on_result,
            on_progress=self._on_progress,
            on_done=self._on_done,
        )
        self._session.start()

    def _stop_scan(self):
        if self._session:
            self._session.cancel()

    def stop(self):
        """Called on app close."""
        self._cancel_refresh()
        if self._session:
            self._session.cancel()
        if demo_agent.active():
            demo_agent.disable()

    # ------------------------------------------------------------------
    # Scan callbacks (worker thread → main thread via post)
    # ------------------------------------------------------------------
    def _on_result(self, device: DeviceStatus):
        self._app.post(self._upsert_row, device)

    def _on_progress(self, done: int, total: int):
        pct = int(done / total * 100) if total else 0
        self._app.post(self._update_progress, pct, done, total)

    def _on_done(self, results: list):
        self._app.post(self._finish_scan, results)

    # ------------------------------------------------------------------
    # GUI updates (main thread only)
    # ------------------------------------------------------------------
    def _upsert_row(self, device: DeviceStatus):
        self._devices[device.ip] = device
        tag    = {"Up": "up", "No SNMP": "nosnmp"}.get(device.status_label, "down")
        descr  = device.descr or "—"
        values = (
            device.ip,
            device.name     or "—",
            device.status_label,
            device.uptime   or "—",
            device.location or "—",
            (descr[:60] + "…") if len(descr) > 60 else descr,
        )
        if device.ip in self._iid_map:
            self._tree.item(self._iid_map[device.ip], values=values, tags=(tag,))
        else:
            iid = self._tree.insert("", tk.END, values=values, tags=(tag,))
            self._iid_map[device.ip] = iid

    def _update_progress(self, pct: int, done: int, total: int):
        self._prog_bar["value"] = pct
        self._prog_label.configure(text=f"{done} / {total}  ({pct}%)")
        self._app.set_status(f"Scanning … {done}/{total} hosts ({pct}%)")

    def _finish_scan(self, results: list):
        self._scanning = False
        self._scan_btn.configure(state=tk.NORMAL)
        self._stop_btn.configure(state=tk.DISABLED)
        self._prog_frame.pack_forget()

        up    = sum(1 for d in results if d.snmp_ok)
        alive = sum(1 for d in results if d.reachable)
        total = len(results)
        self._summary_var.set(
            f"{total} hosts scanned  |  {alive} reachable  |  {up} with SNMP"
        )
        self._app.set_status("Scan complete.")
        self._app.set_status_time()
        self._apply_filter()
        self._schedule_refresh()

    # ------------------------------------------------------------------
    # Table helpers
    # ------------------------------------------------------------------
    def _sort_by(self, col: str):
        rows = [(self._tree.set(iid, col), iid)
                for iid in self._tree.get_children("")]
        rows.sort(key=lambda x: x[0].lower())
        for idx, (_, iid) in enumerate(rows):
            self._tree.move(iid, "", idx)

    def _on_row_double_click(self, event=None):
        sel = self._tree.selection()
        if not sel:
            return
        ip = self._tree.set(sel[0], "ip")
        device = self._devices.get(ip)
        if device:
            self._app.show_device(device)

    # ------------------------------------------------------------------
    # Context menu
    # ------------------------------------------------------------------
    def _on_right_click(self, event):
        iid = self._tree.identify_row(event.y)
        if not iid:
            return
        self._tree.selection_set(iid)
        self._ctx_iid = iid
        self._ctx_menu.post(event.x_root, event.y_root)

    def _ctx_ip(self) -> str:
        return self._tree.set(self._ctx_iid, "ip") if hasattr(self, "_ctx_iid") else ""

    def _ctx_view(self):
        device = self._devices.get(self._ctx_ip())
        if device:
            self._app.show_device(device)

    def _ctx_poll(self):
        ip = self._ctx_ip()
        if ip:
            self._single_ip_var.set(ip)
            self._poll_single()

    def _ctx_copy_ip(self):
        ip = self._ctx_ip()
        if ip:
            self.clipboard_clear()
            self.clipboard_append(ip)
            self._app.set_status(f"Copied: {ip}")

    def _ctx_copy_name(self):
        if not hasattr(self, "_ctx_iid"):
            return
        name = self._tree.set(self._ctx_iid, "name")
        if name and name != "—":
            self.clipboard_clear()
            self.clipboard_append(name)
            self._app.set_status(f"Copied: {name}")

    # ------------------------------------------------------------------
    # Single-IP poll
    # ------------------------------------------------------------------
    def _poll_single(self):
        ip        = self._single_ip_var.get().strip()
        community = self._community_var.get().strip() or "public"
        timeout   = self._config.get("snmp_timeout", 2)
        try:
            port = int(self._port_var.get().strip())
        except ValueError:
            port = 161

        self._app.set_status(f"Polling {ip} …")

        def _worker():
            device = poll_device(ip, community=community,
                                  port=port, snmp_timeout=timeout)
            self._app.post(self._on_single_done, device)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_single_done(self, device: DeviceStatus):
        self._upsert_row(device)
        self._app.set_status(f"Polled {device.ip} — {device.status_label}")
        self._app.set_status_time()
        if device.snmp_ok:
            self._app.show_device(device)

    # ------------------------------------------------------------------
    # Auto-refresh
    # ------------------------------------------------------------------
    def _schedule_refresh(self):
        try:
            interval_ms = int(self._refresh_var.get()) * 1000
        except ValueError:
            interval_ms = 30_000
        if interval_ms > 0:
            self._refresh_job = self.after(interval_ms, self._auto_refresh)

    def _cancel_refresh(self):
        if self._refresh_job:
            self.after_cancel(self._refresh_job)
            self._refresh_job = None

    def _auto_refresh(self):
        if not self._devices:
            return
        community = self._community_var.get().strip() or "public"
        timeout   = self._config.get("snmp_timeout", 2)
        try:
            port = int(self._port_var.get().strip())
        except ValueError:
            port = 161
        ips = list(self._devices.keys())

        def _worker():
            for ip in ips:
                device = poll_device(ip, community=community,
                                      port=port, snmp_timeout=timeout)
                self._app.post(self._upsert_row, device)
            self._app.post(self._app.set_status_time)
            self._app.post(self._schedule_refresh)

        threading.Thread(target=_worker, daemon=True).start()
        self._app.set_status("Auto-refreshing …")
