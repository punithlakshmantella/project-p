"""Generate downloadable per-image PDF moderation reports using ReportLab."""

from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_image_report_pdf(image: dict[str, Any]) -> bytes:
    """Build a structured PDF moderation report for a single image record."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter, title=f"Moderation Report - {image['image_id']}"
    )
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    elements.append(Paragraph("Automated Image Moderation Report", styles["Title"]))
    elements.append(Spacer(1, 12))

    meta_rows = [
        ["Image ID", str(image.get("image_id", ""))],
        ["Filename", str(image.get("filename", ""))],
        ["Uploader", str(image.get("username", ""))],
        ["Status", str(image.get("status", "")).upper()],
        ["Max Confidence", f"{float(image.get('max_confidence', 0)):.2f}%"],
        ["Dimensions", f"{image.get('width', 0)} x {image.get('height', 0)} px"],
        ["Uploaded At", str(image.get("uploaded_at", ""))],
        ["Reviewed By", str(image.get("reviewed_by") or "Automated Pipeline")],
        ["Tags", ", ".join(image.get("tags", [])) or "None"],
    ]
    meta_table = Table(meta_rows, colWidths=[140, 360])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#232F3E")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Decision Explanation", styles["Heading2"]))
    elements.append(Paragraph(str(image.get("decision_reason", "")), styles["Heading4"]))
    elements.append(Paragraph(str(image.get("explanation", "")), styles["BodyText"]))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Detected Moderation Labels", styles["Heading2"]))
    labels = image.get("labels", [])
    if labels:
        lbl_rows = [["Label", "Parent Category", "Confidence"]]
        for lbl in labels:
            lbl_rows.append(
                [
                    str(lbl.get("name", "")),
                    str(lbl.get("parent", "") or "-"),
                    f"{float(lbl.get('confidence', 0)):.2f}%",
                ]
            )
        lbl_table = Table(lbl_rows, colWidths=[190, 190, 120])
        lbl_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#FF9900")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#111827")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(lbl_table)
    else:
        elements.append(Paragraph("No unsafe moderation labels were detected.", styles["BodyText"]))

    elements.append(Spacer(1, 14))
    elements.append(Paragraph("Activity Timeline", styles["Heading2"]))
    history = image.get("history", [])
    if history:
        hist_rows = [["Timestamp", "Action", "Actor", "Details"]]
        for entry in history:
            hist_rows.append(
                [
                    str(entry.get("timestamp", ""))[:19],
                    str(entry.get("action", "")),
                    str(entry.get("actor_email", "")),
                    str(entry.get("details", "")),
                ]
            )
        hist_table = Table(hist_rows, colWidths=[115, 95, 130, 160])
        hist_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#232F3E")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(hist_table)

    doc.build(elements)
    return buffer.getvalue()
