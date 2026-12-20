import io
import re
from urllib.parse import urlparse, parse_qs
import cv2
import numpy as np
from PIL import Image, ImageChops, ImageEnhance
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

class ReceiptAnalysis(BaseModel):
    is_payment_receipt: bool = Field(description="True ONLY if the image is a digital UPI or bank payment confirmation screenshot/receipt. False for selfies, landscapes, random objects, or QR codes.")
    app_name: str = Field(description="Name of the UPI or Bank app shown (e.g., Google Pay, PhonePe, Paytm, HDFC Bank, Unknown)")
    utr_number: str = Field(description="The 12-digit UTR, UPI Ref No, or RRN number. Return 'UNKNOWN' if not visible.")
    amount: float = Field(description="Transaction amount in INR as a number. Return 0.0 if not found.")
    payee_name_or_vpa: str = Field(description="Name or UPI ID of the receiver/merchant. Return 'UNKNOWN' if not found.")
    visual_tampering_suspected: bool = Field(description="True if fonts, alignment, ₹ symbol, status icon, or layout look fake or edited.")
    confidence_notes: str = Field(description="Short 1-2 sentence explanation of visual findings and any red flags.")

class ScamTextAnalysis(BaseModel):
    is_scam: bool = Field(description="True if the SMS/WhatsApp message shows phishing, fake bank credit, fake cashback, or 'enter PIN to receive money' scam patterns.")
    risk_level: str = Field(description="'HIGH RISK (Scam)', 'SUSPICIOUS', or 'LOOKS SAFE'")
    explanation: str = Field(description="Clear 2-sentence explanation of why this message is safe or dangerous.")

def generate_ela_image(uploaded_image: Image.Image, quality: int = 90) -> Image.Image:
    """Runs Error Level Analysis (ELA) to highlight edited pixel regions."""
    rgb_img = uploaded_image.convert("RGB")
    buffer = io.BytesIO()
    rgb_img.save(buffer, "JPEG", quality=quality)
    buffer.seek(0)
    compressed_img = Image.open(buffer)
    
    ela_img = ImageChops.difference(rgb_img, compressed_img)
    extrema = ela_img.getextrema()
    max_diff = max([ex[1] for ex in extrema]) or 1
    scale = 255.0 / max_diff
    return ImageEnhance.Brightness(ela_img).enhance(scale * 0.7)

def inspect_qr_code(uploaded_image: Image.Image) -> dict | None:
    """Uses OpenCV to check if the uploaded image contains a QR code."""
    cv_img = cv2.cvtColor(np.array(uploaded_image.convert("RGB")), cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()
    data, bbox, _ = detector.detectAndDecode(cv_img)
    
    if not data:
        return None

    data_clean = data.strip()
    if data_clean.lower().startswith("upi://pay"):
        parsed = urlparse(data_clean)
        params = parse_qs(parsed.query)
        return {
            "type": "UPI_QR",
            "raw_data": data_clean,
            "payee_vpa": params.get("pa", ["Unknown VPA"])[0],
            "payee_name": params.get("pn", ["Unknown Merchant"])[0],
            "amount": params.get("am", ["Not fixed"])[0]
        }
    elif data_clean.lower().startswith(("http://", "https://")):
        return {"type": "WEB_LINK_QR", "raw_data": data_clean}
    else:
        return {"type": "PRODUCT_OR_TEXT_QR", "raw_data": data_clean}

def validate_utr_format(utr: str) -> tuple[bool, str]:
    """Deterministic Python rule check for Indian NPCI 12-digit UTR format."""
    clean = re.sub(r"\D", "", str(utr))
    if len(clean) != 12:
        return False, f"Invalid UTR length ({len(clean)} digits instead of 12)."
    if len(set(clean)) <= 2:
        return False, "Suspicious repeated digits in UTR (e.g., 111111111111)."
    if clean in ["123456789012", "012345678901"]:
        return False, "Dummy sequential UTR detected."
    return True, "Valid 12-digit NPCI UTR format."

def analyze_payment_screenshot(api_key: str, uploaded_image: Image.Image, expected_payee: str = "") -> dict:
    """Runs Non-Receipt validation, ELA pixel forensics, and Gemini Vision inspection with auto-fallback."""
    ela_image = generate_ela_image(uploaded_image)
    
    img_byte_arr = io.BytesIO()
    uploaded_image.convert("RGB").save(img_byte_arr, format="JPEG")
    img_bytes = img_byte_arr.getvalue()

    client = genai.Client(api_key=api_key.strip())
    prompt = """
    You are a forensic payment auditor inspecting an uploaded image.
    First, determine if this image is actually a UPI or Bank transfer confirmation screenshot.
    If it is NOT a payment receipt (for example, a scenery photo, selfie, QR code, or random object), set is_payment_receipt to False.
    If it IS a payment screenshot, extract:
    1. App name (GPay, PhonePe, Paytm, BHIM, or official Bank app).
    2. The exact 12-digit UTR / UPI Reference Number / RRN.
    3. The rupee amount paid.
    4. The receiver's name or UPI ID (VPA).
    5. Whether the image shows signs of a fake UPI spoof app or photo editing (mismatched font weights, blurry edited boxes, wrong checkmarks, or spacing anomalies).
    """

    models_to_try = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]
    response = None
    last_error = None

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                    prompt
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ReceiptAnalysis,
                    temperature=0.1,
                ),
            )
            break
        except Exception as err:
            last_error = err
            continue

    if response is None:
        raise last_error

    result = ReceiptAnalysis.model_validate_json(response.text)

    if not result.is_payment_receipt:
        return {"is_receipt": False, "reason": result.confidence_notes}
    
    clean_utr = re.sub(r"\D", "", result.utr_number) or result.utr_number
    utr_valid, utr_msg = validate_utr_format(clean_utr)
    
    risk_flags = []
    if result.visual_tampering_suspected:
        risk_flags.append(f"Visual UI/Font Anomaly: {result.confidence_notes}")
    if not utr_valid:
        risk_flags.append(utr_msg)
    if expected_payee.strip() and result.payee_name_or_vpa != "UNKNOWN":
        if expected_payee.strip().lower() not in result.payee_name_or_vpa.lower():
            risk_flags.append(f"Payee Mismatch: Paid to '{result.payee_name_or_vpa}' instead of '{expected_payee}'.")

    if risk_flags:
        verdict = "HIGH RISK (Suspicious)"
        reason = " | ".join(risk_flags)
    else:
        verdict = "Visually Clean (Verify in Bank)"
        reason = result.confidence_notes

    return {
        "is_receipt": True,
        "app_name": result.app_name,
        "utr": clean_utr,
        "amount": result.amount,
        "payee": result.payee_name_or_vpa,
        "verdict": verdict,
        "reason": reason,
        "ela_image": ela_image
    }

def analyze_scam_message(api_key: str, message_text: str) -> ScamTextAnalysis:
    """Checks pasted SMS or WhatsApp payment messages for Indian UPI/bank scam patterns."""
    client = genai.Client(api_key=api_key.strip())
    prompt = f"""
    Analyze this SMS or WhatsApp message received by an Indian merchant or user:
    "{message_text}"
    
    Check for common Indian financial scams:
    - Fake bank credit SMS sent from a regular 10-digit mobile number instead of an official bank sender ID
    - 'Scan QR / Enter UPI PIN to receive money' traps
    - Phishing links claiming KYC expiry, electricity disconnection, or cashback rewards.
    """
    models_to_try = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]
    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ScamTextAnalysis,
                    temperature=0.1,
                ),
            )
            return ScamTextAnalysis.model_validate_json(response.text)
        except Exception:
            continue
    raise RuntimeError("Could not analyze message right now. Please try again.")