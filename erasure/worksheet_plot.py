"""Render the article's worksheet chart from the published per-sector counts."""

import csv
from io import BytesIO
from pathlib import Path

import pypdfium2
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas


HERE = Path(__file__).resolve().parent


def main():
    with (HERE / "data/worksheet.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    buffer = BytesIO()
    width, height = 680, 288
    pdf = canvas.Canvas(buffer, pagesize=(width, height), invariant=True)
    ink, muted, pale, ochre = (HexColor(h) for h in ("#202B33", "#455662", "#D9E2E5", "#A64C2C"))
    pdf.setFillColorRGB(1, 1, 1)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)

    def label(x, y, text, font="Helvetica", size=11, color=ink, align="left"):
        pdf.setFont(font, size)
        pdf.setFillColor(color)
        if align == "right":
            pdf.drawRightString(x, y, text)
        else:
            pdf.drawString(x, y, text)

    label(18, 259, "How many cell values depend on the missing sector?", "Helvetica-Bold", 19)
    for x, color, caption in ((18, ochre, "Two or more integers verified"), (262, pale, "Unresolved")):
        pdf.setFillColor(color)
        pdf.rect(x, 230, 13, 9, fill=1, stroke=0)
        label(x + 20, 229, caption, size=11)
    label(18, 201, "Sector", "Helvetica-Bold", 10, muted)
    label(83, 201, "Numeric cells after the gap", "Helvetica-Bold", 10, muted)
    label(660, 201, "Variable / total", "Helvetica-Bold", 10, muted, align="right")
    maximum = max(int(r["numeric_elements"]) for r in rows)
    scale = 440 / maximum
    for i, r in enumerate(rows):
        y = 175 - 25 * i
        total, variable = int(r["numeric_elements"]), int(r["variable_integer_cells"])
        label(18, y, r["archive_sector"], size=12)
        if total:
            pdf.setFillColor(pale)
            pdf.rect(83, y - 1, total * scale, 12, fill=1, stroke=0)
        if variable:
            pdf.setFillColor(ochre)
            pdf.rect(83, y - 1, variable * scale, 12, fill=1, stroke=0)
        label(660, y, f"{variable} / {total}", "Helvetica-Bold" if variable == 209 else "Helvetica",
              size=12, align="right")
    pdf.showPage()
    pdf.save()
    document = pypdfium2.PdfDocument(buffer.getvalue())
    page = document[0]
    bitmap = page.render(scale=2)
    bitmap.to_pil().save(HERE / "worksheet.png")
    bitmap.close()
    page.close()
    document.close()


if __name__ == "__main__":
    main()
