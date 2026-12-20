import io
import re
from datetime import datetime
import pandas as pd
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

def extract_utrs_from_bank_csv(df: pd.DataFrame) -> list:
    """
    Scans every cell in an uploaded bank statement CSV/Excel file
    to extract all 12-digit Indian UPI UTR numbers automatically.
    """
    found_utrs = set()
    for col in df.columns:
        for val in df[col].dropna().astype(str):
            matches = re.findall(r"\b\d{12}\b", val)
            for m in matches:
                found_utrs.add(m)
    return list(found_utrs)

def export_khata_excel(df: pd.DataFrame) -> bytes:
    """Exports the Daily Sales Khata table into a downloadable Excel file."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Daily_UPI_Khata")
    return output.getvalue()

def generate_cybercrime_pdf(
    original_img: Image.Image,
    ela_img: Image.Image,
    utr: str,
    amount: float,
    app_name: str,
    payee: str,
    reason: str
) -> bytes:
    """
    Generates a clean Cybercrime / Police Complaint Evidence PDF
    embedding both the suspicious screenshot and the ELA pixel heatmap.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Header
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, height - 50, "UPI PAYMENT FRAUD & TAMPERING EVIDENCE REPORT")
    
    c.setFont("Helvetica", 10)
    c.drawString(40, height - 70, f"Generated On: {datetime.now().strftime('%d-%b-%Y %I:%M %p')} | National Cybercrime Helpline: 1930")
    c.line(40, height - 80, width - 40, height - 80)

    # Transaction Details
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, height - 105, "1. Suspect Transaction Details")
    c.setFont("Helvetica", 11)
    c.drawString(50, height - 125, f"Claimed App: {app_name}")
    c.drawString(50, height - 143, f"Claimed Amount: INR {amount:,.2f}")
    c.drawString(50, height - 161, f"Extracted UTR / Ref No: {utr}")
    c.drawString(50, height - 179, f"Payee Name / VPA Shown: {payee}")

    # Forensic Findings
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, height - 210, "2. Automated Forensic Findings")
    c.setFont("Helvetica", 10)
    # Wrap long reason text cleanly
    words = reason.split()
    line = ""
    y_pos = height - 230
    for word in words:
        if len(line + word) < 85:
            line += word + " "
        else:
            c.drawString(50, y_pos, line.strip())
            y_pos -= 15
            line = word + " "
    if line:
        c.drawString(50, y_pos, line.strip())

    # Side-by-Side Visual Evidence
    img_y = y_pos - 290
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, img_y + 265, "Original Screenshot Submitted:")
    c.drawString(310, img_y + 265, "Pixel Tampering Map (ELA):")

    orig_buf = io.BytesIO()
    original_img.convert("RGB").save(orig_buf, format="JPEG")
    orig_buf.seek(0)

    ela_buf = io.BytesIO()
    ela_img.convert("RGB").save(ela_buf, format="JPEG")
    ela_buf.seek(0)

    c.drawImage(ImageReader(orig_buf), 50, img_y, width=220, height=250, preserveAspectRatio=True)
    c.drawImage(ImageReader(ela_buf), 310, img_y, width=220, height=250, preserveAspectRatio=True)

    # Footer
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(40, 40, "Note: Submit this report along with your official Bank Account Statement at cybercrime.gov.in")

    c.save()
    buffer.seek(0)
    return buffer.getvalue()