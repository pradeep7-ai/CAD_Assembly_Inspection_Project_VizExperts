from pathlib import Path
from io import BytesIO
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "submission" / "CAD_Assembly_Inspection_Summary.pdf"
PAGE_W, PAGE_H = landscape(A4)
M = 34


def draw_wrapped(c, text, x, y, max_width, font="Helvetica", size=9.5, leading=14, color=colors.HexColor("#222222")):
    c.setFont(font, size)
    c.setFillColor(color)
    words = text.split()
    line = ""
    for word in words:
        trial = (line + " " + word).strip()
        if c.stringWidth(trial, font, size) <= max_width:
            line = trial
        else:
            c.drawString(x, y, line)
            y -= leading
            line = word
    if line:
        c.drawString(x, y, line)
        y -= leading
    return y


def draw_header(c, title, sub=None):
    c.setFillColor(colors.HexColor("#17212B"))
    c.setFont("Helvetica-Bold", 20)
    c.drawString(M, PAGE_H-M-18, title)
    if sub:
        c.setFillColor(colors.HexColor("#5B6570"))
        c.setFont("Helvetica", 9)
        c.drawString(M, PAGE_H-M-36, sub)
    c.setStrokeColor(colors.HexColor("#D7DDE3"))
    c.line(M, PAGE_H-M-47, PAGE_W-M, PAGE_H-M-47)


def draw_footer(c, page_no):
    c.setStrokeColor(colors.HexColor("#D7DDE3"))
    c.line(M, 25, PAGE_W-M, 25)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.setFont("Helvetica", 7.5)
    c.drawString(M, 13, "CAD assembly inspection prototype | selected fastener locations only")
    c.drawRightString(PAGE_W-M, 13, f"Page {page_no}")


def draw_image_fit(c, img_path, x, y, max_w, max_h):
    img = Image.open(img_path).convert("RGB")
    iw, ih = img.size
    scale = min(max_w / iw, max_h / ih)
    dw, dh = iw * scale, ih * scale
    # Compress the embedded image to JPEG to keep the submission under 1 MB.
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=72, optimize=True)
    buf.seek(0)
    c.drawImage(ImageReader(buf), x + (max_w-dw)/2, y + (max_h-dh)/2, width=dw, height=dh, preserveAspectRatio=True, mask="auto")
    return dw, dh


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=landscape(A4), pageCompression=1)

    # PAGE 1 - overview, runnable steps, observed outputs
    draw_header(c, "CAD-Based Assembly Inspection", "Problem Statement 1 prototype and Problem Statement 2 high-level architecture")
    y = PAGE_H - 100
    c.setFillColor(colors.HexColor("#24435C")); c.setFont("Helvetica-Bold", 13)
    c.drawString(M, y, "Objective")
    y -= 19
    y = draw_wrapped(c, "Compare a real assembly photograph with the CAD reference and its pixel-labelled mask. The prototype uses the JSON StencilValue mapping to locate selected fasteners, then screens their corresponding real-image regions for visible texture and edges.", M, y, PAGE_W-2*M, size=9.5, leading=14)
    y -= 6
    c.setFillColor(colors.HexColor("#24435C")); c.setFont("Helvetica-Bold", 12)
    c.drawString(M, y, "Generated sample results")
    y -= 19
    # table
    colx = [M, M+155, M+300, M+405, M+515, PAGE_W-M]
    headers = ["Dataset / image", "Screened", "Present", "Not detected", "Review"]
    c.setFillColor(colors.HexColor("#E9EEF3")); c.rect(M, y-17, PAGE_W-2*M, 20, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#263746")); c.setFont("Helvetica-Bold", 8.5)
    for i,h in enumerate(headers): c.drawString(colx[i]+5, y-11, h)
    y -= 23
    rows = [
        ("Dataset1 / reference", "5 / 32", "5", "0", "0"),
        ("Dataset1 / test1", "5 / 32", "4", "1", "0"),
        ("Dataset1 / test2", "5 / 32", "5", "0", "0"),
        ("Dataset1 / test3", "5 / 32", "4", "0", "1"),
        ("TestCase2 / reference", "4 / 32", "2", "2", "0"),
    ]
    c.setFont("Helvetica", 8.5)
    for ri,row in enumerate(rows):
        if ri % 2 == 0:
            c.setFillColor(colors.HexColor("#F7F9FB")); c.rect(M, y-15, PAGE_W-2*M, 18, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#263238"))
        for i,val in enumerate(row): c.drawString(colx[i]+5, y-9, val)
        y -= 18
    y -= 25
    c.setFillColor(colors.HexColor("#24435C")); c.setFont("Helvetica-Bold", 12)
    c.drawString(M, y, "How to run")
    y -= 17
    c.setFont("Courier", 8.4); c.setFillColor(colors.HexColor("#17212B"))
    for line in [
        "python -m venv .venv",
        ".venv\\Scripts\\activate",
        "python -m pip install -r requirements.txt",
        "python run_inspection.py --dataset TestCase2 --image reference",
        "python run_inspection.py --all",
    ]:
        c.drawString(M+4, y, line); y -= 13
    y -= 4
    c.setFont("Helvetica-Bold", 10); c.setFillColor(colors.HexColor("#9A3412"))
    c.drawString(M, y, "Important limitation")
    y -= 14
    draw_wrapped(c, "This is a dataset-specific prototype, not a trained production detector. It automatically screens five labelled fastener positions in Dataset1 and four in TestCase2. The remaining 27/28 JSON parts are marked NOT ASSESSED rather than guessed. Confirm screenshots visually before submission. One uncalibrated 2D photo cannot certify 3D dimensions.", M, y, PAGE_W-2*M, size=8.8, leading=12, color=colors.HexColor("#6B341E"))
    draw_footer(c, 1)
    c.showPage()

    # PAGE 2 - TestCase2 screenshot
    draw_header(c, "Problem Statement 1 - TestCase2", "Rear mounting plate: four expected M8 bolt positions")
    shot = ROOT / "outputs" / "TestCase2" / "reference" / "06_dashboard_screenshot.png"
    draw_image_fit(c, shot, M, 58, PAGE_W-2*M, PAGE_H-125)
    c.setFillColor(colors.HexColor("#334155")); c.setFont("Helvetica", 8)
    c.drawString(M, 42, "Prototype result: two upper positions are not detected; two lower bolts are detected. See the CSV/JSON in the project outputs for instance names and measurements.")
    draw_footer(c, 2)
    c.showPage()

    # PAGE 3 - Dataset1 test image
    draw_header(c, "Problem Statement 1 - Dataset1 Test 1", "Front face: five fastener positions from the mask and JSON")
    shot = ROOT / "outputs" / "Dataset1" / "test1" / "06_dashboard_screenshot.png"
    draw_image_fit(c, shot, M, 58, PAGE_W-2*M, PAGE_H-125)
    c.setFillColor(colors.HexColor("#334155")); c.setFont("Helvetica", 8)
    c.drawString(M, 42, "Prototype result: four positions are detected and the top-right fastener position is not detected.")
    draw_footer(c, 3)
    c.showPage()

    # PAGE 4 - Problem Statement 2 architecture
    draw_header(c, "Problem Statement 2 - Position and Dimension Inspection", "High-level architecture for a production-capable extension")
    boxes = [
        ("1. CAD extraction", "Export part IDs, 3D geometry, nominal dimensions, transforms and tolerances from STEP/IGES/CAD."),
        ("2. Real data capture", "Use calibrated cameras from multiple views, or a depth camera / 3D scanner."),
        ("3. Detection and segmentation", "Detect each physical part and estimate its 2D mask or 3D point cloud."),
        ("4. CAD-to-real registration", "Calibrate camera coordinates and align the real scan to CAD coordinates (feature registration + ICP)."),
        ("5. Geometric comparison", "Compare component identity, translation, rotation, diameter, thickness and shape deviation."),
        ("6. Inspection decision", "Generate PASS / MISSING / MISPLACED / DIMENSION OUT-OF-TOLERANCE / REVIEW with evidence."),
    ]
    x1, x2 = M+20, PAGE_W-M-20
    y_top = PAGE_H-112
    box_w, box_h, gap = PAGE_W-2*M-40, 55, 14
    for i,(title,desc) in enumerate(boxes):
        y = y_top - i*(box_h+gap) - box_h
        c.setFillColor(colors.HexColor("#EAF1F7" if i%2==0 else "#F5F7FA"))
        c.setStrokeColor(colors.HexColor("#A9BAC9")); c.roundRect(x1, y, box_w, box_h, 8, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#17324D")); c.setFont("Helvetica-Bold", 10)
        c.drawString(x1+12, y+box_h-19, title)
        draw_wrapped(c, desc, x1+12, y+box_h-34, box_w-24, size=8.2, leading=10, color=colors.HexColor("#344054"))
        if i < len(boxes)-1:
            c.setStrokeColor(colors.HexColor("#64748B")); c.setLineWidth(1.4)
            cx = (x1+x2)/2
            c.line(cx, y-2, cx, y-gap+3)
            c.line(cx-4, y-gap+8, cx, y-gap+3)
            c.line(cx+4, y-gap+8, cx, y-gap+3)
    c.setFillColor(colors.HexColor("#9A3412")); c.setFont("Helvetica-Bold", 8.5)
    c.drawString(M, 43, "3D dimension verification requires calibrated measurement data (multi-view or 3D scan) and engineering tolerances.")
    draw_footer(c, 4)
    c.showPage()

    c.save()
    print(f"Created: {OUT}")
    print(f"Size: {OUT.stat().st_size/1024:.1f} KB")

if __name__ == "__main__":
    main()
