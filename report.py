"""
Report generator — HTML (Jinja2) and PDF (reportlab) outputs.
"""

import os
import time
from dataclasses import dataclass, field
from typing import Optional

from jinja2 import Environment, BaseLoader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)

from scanner import DeviceStatus


# ---------------------------------------------------------------------------
# HTML template (embedded — no external file needed)
# ---------------------------------------------------------------------------
_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>SNMP Network Report — {{ generated_at }}</title>
<style>
  :root {
    --bg: #0f1117; --panel: #1a1f2e; --accent: #3a7bd5;
    --fg: #dce1ec; --muted: #8a9ab5;
    --up: #2ecc71; --nosnmp: #f39c12; --down: #e74c3c;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--fg);
         font-family: 'Segoe UI', Arial, sans-serif; font-size: 14px; }
  .container { max-width: 1100px; margin: 0 auto; padding: 32px 24px; }
  header { border-bottom: 2px solid var(--accent); padding-bottom: 16px; margin-bottom: 28px; }
  header h1 { font-size: 24px; color: var(--accent); }
  header p  { color: var(--muted); margin-top: 4px; }

  .summary { display: flex; gap: 16px; margin-bottom: 32px; flex-wrap: wrap; }
  .card { background: var(--panel); border-radius: 8px;
          padding: 20px 28px; flex: 1; min-width: 140px; text-align: center; }
  .card .num { font-size: 36px; font-weight: bold; }
  .card .lbl { color: var(--muted); font-size: 12px; margin-top: 4px; text-transform: uppercase; }
  .card.up    .num { color: var(--up); }
  .card.nosnmp .num { color: var(--nosnmp); }
  .card.down  .num { color: var(--down); }

  table { width: 100%; border-collapse: collapse; background: var(--panel);
          border-radius: 8px; overflow: hidden; }
  thead th { background: #252b3b; color: var(--muted); font-size: 11px;
             text-transform: uppercase; letter-spacing: .05em;
             padding: 10px 14px; text-align: left; }
  tbody td { padding: 10px 14px; border-bottom: 1px solid #222; }
  tbody tr:last-child td { border-bottom: none; }
  tbody tr:hover { background: #1e2535; }

  .dot { display: inline-block; width: 10px; height: 10px;
         border-radius: 50%; margin-right: 6px; vertical-align: middle; }
  .up-dot    { background: var(--up); }
  .nosnmp-dot { background: var(--nosnmp); }
  .down-dot  { background: var(--down); }
  .up-text    { color: var(--up); }
  .nosnmp-text { color: var(--nosnmp); }
  .down-text  { color: var(--down); }

  footer { margin-top: 40px; color: var(--muted); font-size: 12px; text-align: center; }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>SNMP Network Supervision Report</h1>
    <p>Generated: {{ generated_at }} &nbsp;|&nbsp; Subnet: {{ subnet }}</p>
  </header>

  <div class="summary">
    <div class="card"><div class="num">{{ total }}</div><div class="lbl">Hosts Scanned</div></div>
    <div class="card up"><div class="num">{{ up_count }}</div><div class="lbl">SNMP Up</div></div>
    <div class="card nosnmp"><div class="num">{{ nosnmp_count }}</div><div class="lbl">No SNMP</div></div>
    <div class="card down"><div class="num">{{ down_count }}</div><div class="lbl">Unreachable</div></div>
  </div>

  <table>
    <thead>
      <tr>
        <th>IP Address</th>
        <th>Status</th>
        <th>Device Name</th>
        <th>Uptime</th>
        <th>Location</th>
        <th>Contact</th>
        <th>Description</th>
      </tr>
    </thead>
    <tbody>
    {% for d in devices %}
      {% if d.status_label == "Up" %}
        {% set css = "up" %}
      {% elif d.status_label == "No SNMP" %}
        {% set css = "nosnmp" %}
      {% else %}
        {% set css = "down" %}
      {% endif %}
      <tr>
        <td style="font-family: monospace;">{{ d.ip }}</td>
        <td>
          <span class="dot {{ css }}-dot"></span>
          <span class="{{ css }}-text">{{ d.status_label }}</span>
        </td>
        <td>{{ d.name or "—" }}</td>
        <td>{{ d.uptime or "—" }}</td>
        <td>{{ d.location or "—" }}</td>
        <td>{{ d.contact or "—" }}</td>
        <td style="max-width:260px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;"
            title="{{ d.descr }}">{{ (d.descr[:70] + "…") if d.descr|length > 70 else (d.descr or "—") }}</td>
      </tr>
    {% endfor %}
    </tbody>
  </table>

  <footer>
    SNMP Network Supervisor &mdash; Cours Administration et supervision des réseaux
  </footer>
</div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def generate_html(
    devices: list[DeviceStatus],
    output_path: str,
    subnet: str = "—",
) -> str:
    """Render an HTML report. Returns the absolute output path."""
    env = Environment(loader=BaseLoader())
    tmpl = env.from_string(_HTML_TEMPLATE)

    up     = sum(1 for d in devices if d.snmp_ok)
    nosnmp = sum(1 for d in devices if d.reachable and not d.snmp_ok)
    down   = sum(1 for d in devices if not d.reachable)

    html = tmpl.render(
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        subnet=subnet,
        devices=sorted(devices, key=lambda d: (not d.reachable, not d.snmp_ok, d.ip)),
        total=len(devices),
        up_count=up,
        nosnmp_count=nosnmp,
        down_count=down,
    )

    output_path = os.path.abspath(output_path)
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return output_path


def generate_pdf(
    devices: list[DeviceStatus],
    output_path: str,
    subnet: str = "—",
) -> str:
    """Render a PDF report using reportlab. Returns the absolute output path."""
    output_path = os.path.abspath(output_path)

    # ---- colours ----
    DARK   = colors.HexColor("#1a1f2e")
    DARKER = colors.HexColor("#0f1117")
    ACCENT = colors.HexColor("#3a7bd5")
    FG     = colors.HexColor("#dce1ec")
    MUTED  = colors.HexColor("#8a9ab5")
    C_UP   = colors.HexColor("#2ecc71")
    C_NS   = colors.HexColor("#f39c12")
    C_DN   = colors.HexColor("#e74c3c")
    WHITE  = colors.white

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1.8*cm, rightMargin=1.8*cm,
        topMargin=2*cm,    bottomMargin=2*cm,
    )

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle("title",
        fontSize=18, textColor=ACCENT, spaceAfter=4,
        fontName="Helvetica-Bold",
    )
    style_sub = ParagraphStyle("sub",
        fontSize=9, textColor=MUTED, spaceAfter=16,
    )
    style_section = ParagraphStyle("section",
        fontSize=11, textColor=FG, spaceAfter=8,
        fontName="Helvetica-Bold",
    )
    style_normal = ParagraphStyle("normal",
        fontSize=8, textColor=FG,
    )

    story = []

    # Header
    story.append(Paragraph("SNMP Network Supervision Report", style_title))
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    story.append(Paragraph(f"Generated: {ts}   |   Subnet: {subnet}", style_sub))
    story.append(HRFlowable(width="100%", thickness=1, color=ACCENT,
                            spaceAfter=16))

    # Summary table
    up     = sum(1 for d in devices if d.snmp_ok)
    nosnmp = sum(1 for d in devices if d.reachable and not d.snmp_ok)
    down   = sum(1 for d in devices if not d.reachable)
    total  = len(devices)

    summary_data = [
        ["Hosts Scanned", "SNMP Up", "No SNMP", "Unreachable"],
        [str(total), str(up), str(nosnmp), str(down)],
    ]
    summary_table = Table(summary_data, colWidths=[4*cm]*4)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0), (-1,0), DARKER),
        ("BACKGROUND",   (0,1), (-1,1), DARK),
        ("TEXTCOLOR",    (0,0), (-1,0), MUTED),
        ("TEXTCOLOR",    (1,1), (1,1),  C_UP),
        ("TEXTCOLOR",    (2,1), (2,1),  C_NS),
        ("TEXTCOLOR",    (3,1), (3,1),  C_DN),
        ("FONTNAME",     (0,1), (-1,1), "Helvetica-Bold"),
        ("FONTSIZE",     (0,0), (-1,0), 8),
        ("FONTSIZE",     (0,1), (-1,1), 20),
        ("ALIGN",        (0,0), (-1,-1), "CENTER"),
        ("VALIGN",       (0,0), (-1,-1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [DARKER, DARK]),
        ("ROUNDEDCORNERS", [6]),
        ("TOPPADDING",   (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0), (-1,-1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.6*cm))

    # Device table
    story.append(Paragraph("Device List", style_section))

    headers = ["IP Address", "Status", "Name", "Uptime", "Location", "Description"]
    col_w   = [3.0*cm, 2.2*cm, 3.5*cm, 2.8*cm, 3.0*cm, 3.5*cm]

    def _wrap(text, maxlen=40):
        if not text:
            return "—"
        return (text[:maxlen] + "…") if len(text) > maxlen else text

    sorted_devs = sorted(
        devices, key=lambda d: (not d.reachable, not d.snmp_ok, d.ip)
    )

    rows = [headers]
    row_colors = [DARKER]
    for dev in sorted_devs:
        rows.append([
            dev.ip,
            dev.status_label,
            _wrap(dev.name, 22),
            dev.uptime or "—",
            _wrap(dev.location, 22),
            _wrap(dev.descr, 36),
        ])
        row_colors.append(DARK if len(rows) % 2 == 0 else DARKER)

    dev_table = Table(rows, colWidths=col_w, repeatRows=1)
    ts_cmds = [
        ("BACKGROUND",   (0, 0), (-1, 0),  DARKER),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  MUTED),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1,-1),  7.5),
        ("ALIGN",        (0, 0), (-1,-1),  "LEFT"),
        ("VALIGN",       (0, 0), (-1,-1),  "MIDDLE"),
        ("TOPPADDING",   (0, 0), (-1,-1),  5),
        ("BOTTOMPADDING",(0, 0), (-1,-1),  5),
        ("LEFTPADDING",  (0, 0), (-1,-1),  6),
        ("GRID",         (0, 0), (-1,-1),  0.3, colors.HexColor("#2a3040")),
    ]
    # Colour-code status column per row
    STATUS_COL = 1
    for row_idx, dev in enumerate(sorted_devs, start=1):
        if dev.snmp_ok:
            c = C_UP
        elif dev.reachable:
            c = C_NS
        else:
            c = C_DN
        ts_cmds.append(("TEXTCOLOR", (STATUS_COL, row_idx), (STATUS_COL, row_idx), c))
        # Alternate row backgrounds
        bg = DARK if row_idx % 2 == 0 else DARKER
        ts_cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))

    dev_table.setStyle(TableStyle(ts_cmds))
    story.append(dev_table)

    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MUTED))
    story.append(Paragraph(
        "SNMP Network Supervisor — Cours Administration et supervision des réseaux",
        ParagraphStyle("footer", fontSize=7, textColor=MUTED, alignment=1),
    ))

    doc.build(story)
    return output_path


def generate_csv(
    devices: list,
    output_path: str,
    subnet: str = "—",
) -> str:
    """Write a UTF-8 CSV report. Returns the absolute output path."""
    import csv

    output_path = os.path.abspath(output_path)
    fieldnames = [
        "ip", "status", "name", "uptime",
        "location", "contact", "object_id", "descr",
    ]

    sorted_devs = sorted(
        devices, key=lambda d: (not d.reachable, not d.snmp_ok, d.ip)
    )

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for d in sorted_devs:
            writer.writerow({
                "ip":        d.ip,
                "status":    d.status_label,
                "name":      d.name,
                "uptime":    d.uptime,
                "location":  d.location,
                "contact":   d.contact,
                "object_id": d.object_id,
                "descr":     d.descr,
            })

    return output_path


def default_filename(fmt: str) -> str:
    """Return a timestamped default filename for the given format."""
    ts = time.strftime("%Y%m%d_%H%M%S")
    return f"snmp_report_{ts}.{fmt}"
