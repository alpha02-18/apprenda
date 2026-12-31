"""Certificat PDF officiel ENSET Mohammedia — fidèle à l'aperçu web."""
import io
from datetime import date, datetime

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

from apprenda import config

FR_MONTHS = (
    "", "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)

PAPER = HexColor("#fffdf8")
OUTER_BORDER = HexColor("#9aa9be")
INNER_BORDER = HexColor("#c5b48a")
FLOURISH = HexColor("#1d3c63")
FLOURISH_SOFT = HexColor("#d8e1ec")
NAVY = HexColor("#102a4c")
BLUE = HexColor("#134a7e")
INK = HexColor("#0f172a")
SIGN_INK = HexColor("#13233b")
BODY = HexColor("#475569")
MUTE = HexColor("#64748b")
SIGN_LINE = HexColor("#94a3b8")
DASH_LINE = HexColor("#cbd5e1")
GOLD = HexColor("#c59b3f")
GOLD_DARK = HexColor("#b3872e")
GOLD_LIGHT = HexColor("#e4c26b")
GOLD_TEXT = HexColor("#f3d88b")


def _format_fr_date(value=None):
    dt = None
    if isinstance(value, (date, datetime)):
        dt = value
    elif isinstance(value, str) and value.strip():
        token = value.strip().split(" ")[0]
        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(token, fmt).date()
                break
            except ValueError:
                pass
        if dt is None:
            return value.strip()
    if dt is None:
        dt = date.today()
    return f"{dt.day} {FR_MONTHS[dt.month]} {dt.year}"


def _draw_spaced_centered(c, x, y, value, font, size, color, char_space=0.0):
    c.setFillColor(color)
    c.setFont(font, size)
    if not char_space:
        c.drawCentredString(x, y, value)
        return
    width = c.stringWidth(value, font, size) + char_space * max(0, len(value) - 1)
    tx = c.beginText(x - width / 2.0, y)
    tx.setFont(font, size)
    tx.setCharSpace(char_space)
    tx.textOut(value)
    c.drawText(tx)


def _draw_corner_flourish(c, ox, oy, sx, sy):
    """Draw an ornamental corner matching CORNER_FLOURISH_SVG in design.py."""
    c.saveState()
    c.translate(ox, oy)
    c.scale(sx, sy)

    # Outer L-shaped arms
    c.setStrokeColor(FLOURISH)
    c.setLineWidth(1.5)
    c.line(0, 0, 50, 0)
    c.line(0, 0, 0, -50)

    # Inner curved arc
    c.setLineWidth(1.1)
    arc = c.beginPath()
    arc.moveTo(0, -14)
    arc.curveTo(10, -14, 14, -10, 14, 0)
    c.drawPath(arc, fill=0, stroke=1)

    # Subtle filled leaf petal
    petal = c.beginPath()
    petal.moveTo(7, -7)
    petal.curveTo(13, -7, 20, -14, 20, -20)
    petal.curveTo(14, -20, 7, -13, 7, -7)
    petal.close()
    c.setFillColor(FLOURISH_SOFT)
    c.drawPath(petal, fill=1, stroke=0)

    # Two accent dots
    c.setFillColor(FLOURISH)
    c.circle(23, -5, 2.1, fill=1, stroke=0)
    c.circle(5, -23, 2.1, fill=1, stroke=0)
    c.restoreState()


def _draw_logo(c, W, H):
    logo_dir = config.BASE_DIR / "static"
    for fname in ("logo-light.png", "logo.png"):
        path = logo_dir / fname
        if path.exists():
            reader = ImageReader(str(path))
            iw, ih = reader.getSize()
            if ih > 0:
                draw_h = 68
                draw_w = draw_h * (iw / ih)
                c.drawImage(
                    reader,
                    (W - draw_w) / 2.0,
                    H - 118,
                    width=draw_w,
                    height=draw_h,
                    mask="auto",
                )
                return

    # Fallback UH2 | ENSET header badge if no logo image is available
    box_w, box_h = 80, 28
    bx = W / 2.0 - 12
    by = H - 96
    c.setFillColor(BLUE)
    c.roundRect(bx, by, box_w, box_h, 3, fill=1, stroke=0)
    _draw_spaced_centered(c, bx + box_w / 2.0, by + 9, "ENSET", "Helvetica-Bold", 14, PAPER, 1.0)
    _draw_spaced_centered(c, bx - 26, by + 8, "UH2", "Helvetica-Bold", 15, NAVY, 0.5)


def _draw_seal(c, cx, cy):
    """Draw official gold & navy ribbon seal matching SEAL_SVG in design.py."""
    c.saveState()

    # Left ribbon tail
    c.setFillColor(GOLD)
    left = c.beginPath()
    left.moveTo(cx - 12, cy - 18)
    left.lineTo(cx - 21, cy - 48)
    left.lineTo(cx - 10, cy - 41)
    left.lineTo(cx - 3, cy - 49)
    left.lineTo(cx - 1, cy - 22)
    left.close()
    c.drawPath(left, fill=1, stroke=0)

    # Right ribbon tail
    c.setFillColor(GOLD_DARK)
    right = c.beginPath()
    right.moveTo(cx + 12, cy - 18)
    right.lineTo(cx + 21, cy - 48)
    right.lineTo(cx + 10, cy - 41)
    right.lineTo(cx + 3, cy - 49)
    right.lineTo(cx + 1, cy - 22)
    right.close()
    c.drawPath(right, fill=1, stroke=0)

    # Outer gold & inner navy circles
    c.setFillColor(GOLD)
    c.circle(cx, cy, 30, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.circle(cx, cy, 24, fill=1, stroke=0)

    # Inner dashed gold ring
    c.setStrokeColor(GOLD_LIGHT)
    c.setLineWidth(1.2)
    c.setDash(2.5, 2.5)
    c.circle(cx, cy, 19, fill=0, stroke=1)
    c.setDash()

    _draw_spaced_centered(c, cx, cy - 2.8, "VALIDÉ", "Helvetica-Bold", 7.8, GOLD_TEXT, 0.4)
    c.restoreState()


def render(name, titles, ident, issued_date=None):
    buf = io.BytesIO()
    W, H = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(W, H))

    safe_name = (name or "Apprenant").strip() or "Apprenant"
    safe_titles = [str(t).strip() for t in (titles or []) if str(t).strip()] or ["Formation Python"]
    safe_ident = str(ident or "ENSET-PYTHON")
    date_label = _format_fr_date(issued_date)

    # Ivory paper background
    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Double ornamental border (outer slate-blue, inner warm gold)
    c.setStrokeColor(OUTER_BORDER)
    c.setLineWidth(3)
    c.rect(18, 18, W - 36, H - 36, fill=0, stroke=1)

    c.setStrokeColor(INNER_BORDER)
    c.setLineWidth(1.2)
    c.rect(30, 30, W - 60, H - 60, fill=0, stroke=1)

    # 4 corner flourishes inside the gold border
    _draw_corner_flourish(c, 36, H - 36, 1, 1)
    _draw_corner_flourish(c, W - 36, H - 36, -1, 1)
    _draw_corner_flourish(c, 36, 36, 1, -1)
    _draw_corner_flourish(c, W - 36, 36, -1, -1)

    # Official ENSET Mohammedia logo
    _draw_logo(c, W, H)

    # Title & subtitle
    is_single_module = len(safe_titles) == 1
    subtitle = safe_titles[0].upper() if is_single_module else "FORMATION PYTHON"
    _draw_spaced_centered(c, W / 2.0, H - 166, "CERTIFICAT DE RÉUSSITE", "Times-Bold", 32, NAVY, 1.2)
    _draw_spaced_centered(c, W / 2.0, H - 196, subtitle, "Helvetica-Bold", 13, BLUE, 2.0)

    # Award line & uppercase learner name
    _draw_spaced_centered(c, W / 2.0, H - 234, "Décerné à", "Times-Italic", 15, MUTE)

    display_name = safe_name.upper()
    name_size = 28
    while name_size > 14 and c.stringWidth(display_name, "Helvetica-Bold", name_size) > 600:
        name_size -= 1
    _draw_spaced_centered(c, W / 2.0, H - 276, display_name, "Helvetica-Bold", name_size, INK, 0.8)

    # Description matching web preview
    if is_single_module:
        desc = f"Pour avoir validé avec succès le module « {safe_titles[0]} » à l'ENSET Mohammedia."
    else:
        desc = "Pour avoir validé avec succès l'ensemble des modules de la formation Python à l'ENSET Mohammedia."
    wrapped = simpleSplit(desc, "Helvetica", 13, 640)
    line_step = 19
    desc_y = H - 318
    for i, line in enumerate(wrapped):
        _draw_spaced_centered(c, W / 2.0, desc_y - i * line_step, line, "Helvetica", 13, BODY)

    # Long French issue date (e.g. "31 décembre 2026")
    date_y = desc_y - max(1, len(wrapped)) * line_step - 24
    _draw_spaced_centered(c, W / 2.0, date_y, date_label, "Helvetica-Bold", 13.5, INK)

    # 3-column footer: La Direction | VALIDÉ seal | Le Responsable
    c.setStrokeColor(SIGN_LINE)
    c.setLineWidth(0.9)
    for sx, heading, sub in [
        (205, "La Direction", "ENSET Mohammedia"),
        (W - 205, "Le Responsable", "Formation Python"),
    ]:
        c.line(sx - 85, 148, sx + 85, 148)
        _draw_spaced_centered(c, sx, 128, heading, "Helvetica-Bold", 11.5, SIGN_INK)
        _draw_spaced_centered(c, sx, 112, sub, "Helvetica", 10.5, BODY)

    _draw_seal(c, W / 2.0, 138)

    # Bottom dashed divider & monospace unique certificate ID
    c.setStrokeColor(DASH_LINE)
    c.setLineWidth(0.8)
    c.setDash(3, 3)
    c.line(80, 74, W - 80, 74)
    c.setDash()

    _draw_spaced_centered(c, W / 2.0, 52, safe_ident, "Courier", 10.5, MUTE, 0.5)

    c.save()
    return buf.getvalue()
