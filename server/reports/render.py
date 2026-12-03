"""Render a Report to PDF (ReportLab) or Excel (openpyxl) bytes."""
from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from openpyxl import Workbook
from openpyxl.styles import Font

from server.reports.data import Report


def render_pdf(report: Report) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=report.title)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(report.title, styles["Title"]),
        Spacer(1, 12),
    ]
    data = [report.headers] + [[str(c) for c in row] for row in report.rows]
    if len(data) == 1:
        data.append(["(no records)"] + [""] * (len(report.headers) - 1))
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e79")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
            ]
        )
    )
    story.append(table)
    doc.build(story)
    return buffer.getvalue()


def render_excel(report: Report) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = report.title[:31] or "Report"
    ws.append(report.headers)
    for row in report.rows:
        ws.append(list(row))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for col in ws.columns:
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col) + 2
        ws.column_dimensions[col[0].column_letter].width = min(width, 60)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()