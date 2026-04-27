"""
Device Detail tab — full info for a selected device, + interface table.
"""

import tkinter as tk
from tkinter import ttk
import threading

from scanner import DeviceStatus
from snmp_engine import get_interfaces, SNMPError


class DeviceDetailTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self._app = app
        self._device: DeviceStatus | None = None
        self._build()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build(self):
        # Top: info grid
        info_frame = ttk.Frame(self, style="Panel.TFrame")
        info_frame.pack(fill=tk.X, padx=0, pady=0)

        inner = ttk.Frame(info_frame, style="Panel.TFrame")
        inner.pack(fill=tk.X, padx=16, pady=12)

        ttk.Label(inner, text="Device Detail",
                  font=("Segoe UI", 13, "bold"),
                  style="Panel.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        self._fields = {}
        field_defs = [
            ("ip",        "IP Address",  0, 0),
            ("name",      "Name",        0, 2),
            ("status",    "Status",      1, 0),
            ("uptime",    "Uptime",      1, 2),
            ("contact",   "Contact",     2, 0),
            ("location",  "Location",    2, 2),
            ("object_id", "Object ID",   3, 0),
        ]
        for key, label, row, col in field_defs:
            lbl_w = ttk.Label(inner, text=f"{label}:", style="Panel.TLabel",
                              font=("Segoe UI", 9))
            lbl_w.grid(row=row + 1, column=col, sticky="w",
                       padx=(0, 6), pady=3)
            val_var = tk.StringVar(value="—")
            val_w = ttk.Label(inner, textvariable=val_var,
                              style="Panel.TLabel",
                              font=("Segoe UI", 10, "bold"))
            val_w.grid(row=row + 1, column=col + 1, sticky="w",
                       padx=(0, 30), pady=3)
            self._fields[key] = val_var

        # Description spans full width
        ttk.Label(inner, text="Description:", style="Panel.TLabel",
                  font=("Segoe UI", 9)).grid(
            row=5, column=0, sticky="nw", pady=3)
        self._descr_var = tk.StringVar(value="—")
        ttk.Label(inner, textvariable=self._descr_var, style="Panel.TLabel",
                  wraplength=700, justify="left").grid(
            row=5, column=1, columnspan=3, sticky="w", pady=3)

        # Action buttons
        btn_row = ttk.Frame(inner, style="Panel.TFrame")
        btn_row.grid(row=6, column=0, columnspan=4, sticky="w", pady=(8, 0))
        self._refresh_btn = ttk.Button(btn_row, text="Refresh",
                                       command=self._refresh)
        self._refresh_btn.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_row, text="Back to Dashboard",
                   command=self._go_dashboard).pack(side=tk.LEFT)

        # Status indicator
        self._status_dot = tk.Canvas(btn_row, width=14, height=14,
                                     bg=self._app._colors["panel"],
                                     highlightthickness=0)
        self._status_dot.pack(side=tk.LEFT, padx=(12, 4))
        self._dot = self._status_dot.create_oval(2, 2, 12, 12, fill="#444")
        self._status_lbl = ttk.Label(btn_row, text="—", style="Panel.TLabel")
        self._status_lbl.pack(side=tk.LEFT)

        inner.columnconfigure(1, weight=1)
        inner.columnconfigure(3, weight=1)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=0)

        # Bottom: interface table
        iface_outer = ttk.Frame(self)
        iface_outer.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)

        ttk.Label(iface_outer, text="Interfaces",
                  font=("Segoe UI", 11, "bold")).pack(
            anchor="w", padx=12, pady=(10, 4))

        if_cols = [
            ("index",        "Idx",          50,  "center"),
            ("descr",        "Name",         160, "w"),
            ("type",         "Type",          80, "center"),
            ("speed",        "Speed (bps)",  120, "e"),
            ("mtu",          "MTU",           70, "center"),
            ("phys_addr",    "MAC Address",  140, "center"),
            ("admin_status", "Admin",         70, "center"),
            ("oper_status",  "Oper",          70, "center"),
        ]
        col_ids = [c[0] for c in if_cols]
        self._if_tree = ttk.Treeview(iface_outer, columns=col_ids,
                                      show="headings", selectmode="browse")
        for col_id, header, width, anchor in if_cols:
            self._if_tree.heading(col_id, text=header)
            self._if_tree.column(col_id, width=width, anchor=anchor, minwidth=40)

        self._if_tree.tag_configure("up",   foreground=self._app._colors["up"])
        self._if_tree.tag_configure("down", foreground=self._app._colors["down"])

        vsb2 = ttk.Scrollbar(iface_outer, orient=tk.VERTICAL,
                              command=self._if_tree.yview)
        self._if_tree.configure(yscrollcommand=vsb2.set)
        self._if_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(12, 0))
        vsb2.pack(side=tk.RIGHT, fill=tk.Y)

        self._iface_status = ttk.Label(self, text="", style="Status.TLabel")
        self._iface_status.pack(anchor="w", padx=12, pady=(2, 4))

    # ------------------------------------------------------------------
    # Load a device
    # ------------------------------------------------------------------
    def load(self, device: DeviceStatus):
        self._device = device
        self._populate_info(device)
        self._load_interfaces(device)

    def _populate_info(self, device: DeviceStatus):
        color = device.status_color
        self._status_dot.itemconfigure(self._dot, fill=color)
        self._status_lbl.configure(text=device.status_label)

        mapping = {
            "ip":        device.ip,
            "name":      device.name or "—",
            "status":    device.status_label,
            "uptime":    device.uptime or "—",
            "contact":   device.contact or "—",
            "location":  device.location or "—",
            "object_id": device.object_id or "—",
        }
        for key, val in mapping.items():
            self._fields[key].set(val)
        self._descr_var.set(device.descr or "—")

    def _load_interfaces(self, device: DeviceStatus):
        for iid in self._if_tree.get_children():
            self._if_tree.delete(iid)
        self._iface_status.configure(text="Loading interfaces …")

        def _worker():
            try:
                ifaces = get_interfaces(device.ip, timeout=3)
                self._app.post(self._populate_interfaces, ifaces)
            except SNMPError as exc:
                msg = f"Could not load interfaces: {exc}"
                self._app.post(lambda m=msg: self._iface_status.configure(text=m))

        threading.Thread(target=_worker, daemon=True).start()

    def _populate_interfaces(self, ifaces: list):
        for iid in self._if_tree.get_children():
            self._if_tree.delete(iid)

        for iface in ifaces:
            oper = iface.get("oper_status", "?")
            tag = "up" if oper == "up" else "down"
            self._if_tree.insert("", tk.END, values=(
                iface.get("index", ""),
                iface.get("descr", ""),
                iface.get("type", ""),
                iface.get("speed", ""),
                iface.get("mtu", ""),
                iface.get("phys_addr", ""),
                iface.get("admin_status", ""),
                oper,
            ), tags=(tag,))

        n = len(ifaces)
        self._iface_status.configure(
            text=f"{n} interface{'s' if n != 1 else ''} found"
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _refresh(self):
        if self._device:
            self._load_interfaces(self._device)

    def _go_dashboard(self):
        self._app._nb.select(0)
