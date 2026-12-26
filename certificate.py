"""Certificat PDF bleu marine et or."""
import io
from datetime import date
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

NAVY, GOLD, GREY = HexColor("#102a4c"), HexColor("#c59b3f"), HexColor("#555f6d")

def render(name, titles, ident):
    buf = io.BytesIO(); W, H = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(W, H))

    def corner(color, size):
        c.setFillColor(color)
        for x, y, dx, dy in [(W, H, -1, -1), (0, 0, 1, 1)]:
            p = c.beginPath(); p.moveTo(x, y); p.lineTo(x + dx * size * 1.7, y)
            p.curveTo(x + dx * size * .5, y + dy * size * .2, x + dx * size * .4, y + dy * size * .5, x, y + dy * size * 1.3)
            p.close(); c.drawPath(p, fill=1, stroke=0)

    def text(y, value, font="Helvetica", size=13, color=GREY, x=W / 2):
        c.setFillColor(color); c.setFont(font, size); c.drawCentredString(x, y, value)

    c.setStrokeColor(GOLD); c.setLineWidth(2); c.rect(24, 24, W - 48, H - 48)
    c.setLineWidth(.6); c.rect(31, 31, W - 62, H - 62)
    corner(GOLD, 135); corner(NAVY, 112)
    text(H - 112, "CERTIFICAT", "Times-Bold", 46, NAVY)
    text(H - 140, "D E   R É U S S I T E", "Times-Roman", 16, NAVY)
    c.setStrokeColor(GOLD); c.line(W / 2 - 110, H - 158, W / 2 + 110, H - 158)
    text(H - 195, "CE CERTIFICAT EST FIÈREMENT DÉCERNÉ À")
    size = 40
    while size > 16 and c.stringWidth(name, "Times-BoldItalic", size) > 520:
        size -= 2
    text(H - 248, name, "Times-BoldItalic", size, NAVY)
    c.setDash(2, 3); c.line(180, H - 262, W - 180, H - 262); c.setDash()
    text(H - 290, "pour avoir validé avec succès :")
    for i, line in enumerate(simpleSplit("  •  ".join(titles), "Helvetica-Bold", 13, 500)):
        text(H - 312 - 18 * i, line, "Helvetica-Bold", 13, NAVY)

    x, y = W - 120, H / 2 + 20  # médaille
    c.setFillColor(GOLD)
    for dx in (-24, 6):
        c.rect(x + dx, y - 75, 18, 55, fill=1, stroke=0)
    c.circle(x, y, 44, fill=1, stroke=0)
    c.setFillColor(NAVY); c.circle(x, y, 35, fill=1, stroke=0)
    text(y - 4, "VALIDÉ", "Helvetica-Bold", 13, GOLD, x)

    c.setStrokeColor(NAVY)
    for x, label in [(230, f"Date : {date.today():%d/%m/%Y}"), (W - 230, "Signature du formateur")]:
        c.line(x - 75, 105, x + 75, 105); text(90, label, size=10, x=x)
    text(48, f"Identifiant unique : {ident}", size=9)
    c.save()
    return buf.getvalue()
