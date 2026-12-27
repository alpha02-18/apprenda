"""Certificat PDF officiel ENSET Mohammedia (bleu marine et or)."""
import io
from datetime import date
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

NAVY, GOLD, GREY, SLATE = (
    HexColor("#102a4c"),
    HexColor("#c59b3f"),
    HexColor("#555f6d"),
    HexColor("#1e4b7a"),
)


def render(name, titles, ident, issued_date=None):
    buf = io.BytesIO()
    W, H = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(W, H))

    safe_name = (name or "Apprenant").strip() or "Apprenant"
    safe_titles = [str(t) for t in (titles or []) if str(t).strip()] or ["Formation Python"]
    safe_ident = str(ident or "ENSET-PYTHON")
    date_label = (issued_date or f"{date.today():%d/%m/%Y}").strip()

    def corner(color, size):
        c.setFillColor(color)
        for x, y, dx, dy in [(W, H, -1, -1), (0, 0, 1, 1)]:
            p = c.beginPath()
            p.moveTo(x, y)
            p.lineTo(x + dx * size * 1.7, y)
            p.curveTo(
                x + dx * size * 0.5,
                y + dy * size * 0.2,
                x + dx * size * 0.4,
                y + dy * size * 0.5,
                x,
                y + dy * size * 1.3,
            )
            p.close()
            c.drawPath(p, fill=1, stroke=0)

    def text(y, value, font="Helvetica", size=13, color=GREY, x=W / 2):
        c.setFillColor(color)
        c.setFont(font, size)
        c.drawCentredString(x, y, value)

    # Double ornamental border
    c.setStrokeColor(GOLD)
    c.setLineWidth(2)
    c.rect(24, 24, W - 48, H - 48)
    c.setLineWidth(0.6)
    c.rect(31, 31, W - 62, H - 62)

    corner(GOLD, 132)
    corner(NAVY, 108)

    # Academic institution header
    text(H - 76, "ENSET MOHAMMEDIA  ·  UNIVERSITÉ HASSAN II DE CASABLANCA", "Helvetica-Bold", 10, SLATE)
    text(H - 116, "CERTIFICAT", "Times-Bold", 44, NAVY)
    text(H - 142, "D E   R É U S S I T E", "Times-Roman", 15, NAVY)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.4)
    c.line(W / 2 - 120, H - 158, W / 2 + 120, H - 158)

    text(H - 196, "CE CERTIFICAT EST FIÈREMENT DÉCERNÉ À", "Helvetica", 11.5, GREY)

    size = 38
    while size > 16 and c.stringWidth(safe_name, "Times-BoldItalic", size) > 520:
        size -= 2
    text(H - 248, safe_name, "Times-BoldItalic", size, NAVY)

    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.setDash(2, 3)
    c.line(180, H - 262, W - 180, H - 262)
    c.setDash()

    text(H - 290, "pour avoir validé avec succès :", "Helvetica", 12, GREY)

    joined_titles = "  •  ".join(safe_titles)
    wrapped = simpleSplit(joined_titles, "Helvetica-Bold", 13, 500)
    line_step = 18 if len(wrapped) <= 4 else 14
    title_size = 13 if len(wrapped) <= 4 else 11
    max_lines = 6
    for i, line in enumerate(wrapped[:max_lines]):
        text(H - 314 - line_step * i, line, "Helvetica-Bold", title_size, NAVY)
    if len(wrapped) > max_lines:
        text(H - 314 - line_step * max_lines, "...", "Helvetica-Bold", title_size, NAVY)

    # Gold & Navy official seal
    x, y = W - 122, H / 2 + 14
    c.setFillColor(GOLD)
    for dx in (-24, 6):
        c.rect(x + dx, y - 75, 18, 55, fill=1, stroke=0)
    c.circle(x, y, 44, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.circle(x, y, 35, fill=1, stroke=0)
    text(y - 4, "VALIDÉ", "Helvetica-Bold", 12, GOLD, x)

    # Signatures & date
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.8)
    for sx, label in [
        (230, f"Date : {date_label}"),
        (W - 230, "Signature du formateur"),
    ]:
        c.line(sx - 85, 108, sx + 85, 108)
        text(92, label, "Helvetica", 10, GREY, x=sx)
    text(78, "ENSET Mohammedia — Plateforme Python", "Helvetica", 8.5, SLATE, x=W - 230)

    text(48, f"Identifiant unique : {safe_ident}", "Helvetica", 9, GREY)
    c.save()
    return buf.getvalue()
