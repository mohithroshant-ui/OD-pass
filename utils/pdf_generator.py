"""
PDF generator for OD passes – uses ReportLab.
"""
import io
import qrcode
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm, cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Spacer, Image
from reportlab.lib import colors
from reportlab.pdfgen import canvas


def _make_qr(data, size=120):
    """Return a PIL Image of a QR code."""
    qr = qrcode.QRCode(box_size=4, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white")


def generate_od_pass_pdf(od_pass_data):
    """
    Generate a styled OD pass PDF and return bytes.
    od_pass_data keys:
      pass_id, student_name, roll_no, department, year,
      od_type, event_name, reason, od_date, start_time, end_time,
      hod_name, approved_at
    """
    buf = io.BytesIO()
    width, height = A5

    c = canvas.Canvas(buf, pagesize=A5)

    # ── Background ──────────────────────────────────
    c.setFillColor(HexColor("#0A0F1E"))
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # White card area
    margin = 20
    card_x, card_y = margin, margin
    card_w, card_h = width - 2 * margin, height - 2 * margin
    c.setFillColor(colors.white)
    c.roundRect(card_x, card_y, card_w, card_h, 10, fill=1, stroke=0)

    # ── Header ──────────────────────────────────────
    c.setFillColor(HexColor("#0A0F1E"))
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(width / 2, height - 55, "PassProof")
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#6B7280"))
    c.drawCentredString(width / 2, height - 68, "Smart OD Management System")

    # ── Pass ID ─────────────────────────────────────
    c.setFillColor(HexColor("#7C3AED"))
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width / 2, height - 90, od_pass_data.get("pass_id", ""))

    # ── Divider ─────────────────────────────────────
    c.setStrokeColor(HexColor("#E5E7EB"))
    c.line(margin + 15, height - 100, width - margin - 15, height - 100)

    # ── Student Details ─────────────────────────────
    y = height - 125
    c.setFillColor(HexColor("#111827"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 20, y, "Student Details")
    y -= 18

    fields = [
        ("Name", od_pass_data.get("student_name", "")),
        ("Roll No", od_pass_data.get("roll_no", "")),
        ("Department", od_pass_data.get("department", "")),
        ("Year", od_pass_data.get("year", "")),
    ]
    c.setFont("Helvetica", 9)
    for label, val in fields:
        c.setFillColor(HexColor("#6B7280"))
        c.drawString(margin + 25, y, f"{label}:")
        c.setFillColor(HexColor("#111827"))
        c.drawString(margin + 100, y, str(val))
        y -= 15

    # ── OD Details ──────────────────────────────────
    y -= 8
    c.setFillColor(HexColor("#111827"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 20, y, "OD Details")
    y -= 18

    od_type = od_pass_data.get("od_type", "individual")
    od_fields = [
        ("Type", od_type.title()),
        ("Event/Reason",
         od_pass_data.get("event_name") or od_pass_data.get("reason", "")),
        ("Date", str(od_pass_data.get("od_date", ""))),
        ("Timing",
         f'{od_pass_data.get("start_time","")} – {od_pass_data.get("end_time","")}'),
    ]
    c.setFont("Helvetica", 9)
    for label, val in od_fields:
        c.setFillColor(HexColor("#6B7280"))
        c.drawString(margin + 25, y, f"{label}:")
        c.setFillColor(HexColor("#111827"))
        c.drawString(margin + 100, y, str(val))
        y -= 15

    # ── HOD Approval Stamp ──────────────────────────
    y -= 12
    c.setFillColor(HexColor("#059669"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 20, y, "✓ HOD Approved")
    y -= 15
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#6B7280"))
    c.drawString(margin + 25, y,
                 f"HOD: {od_pass_data.get('hod_name', '')}")
    y -= 13
    c.drawString(margin + 25, y,
                 f"Date: {od_pass_data.get('approved_at', '')}")

    # ── QR Code ─────────────────────────────────────
    qr_img = _make_qr(od_pass_data.get("pass_id", ""))
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)

    from reportlab.lib.utils import ImageReader
    qr_reader = ImageReader(qr_buf)
    qr_size = 70
    c.drawImage(qr_reader,
                width / 2 - qr_size / 2, margin + 15,
                qr_size, qr_size)

    c.setFont("Helvetica", 7)
    c.setFillColor(HexColor("#9CA3AF"))
    c.drawCentredString(width / 2, margin + 8, "Scan to verify")

    c.save()
    buf.seek(0)
    return buf.getvalue()
