# 🛡️ UPI Guard — Payment Screenshot Forensics & Digital Khata

**Live Demo:** [Open UPI Guard App](https://upi-fraud-guard.streamlit.app/)

UPI Guard is a real-world FinTech & accounting security web application built to protect online merchants, WhatsApp sellers, freelancers, and high-value retail counters from fake UPI payment screenshots, reused receipts, and phishing SMS scams.

## 🚀 Key Features
- **Gate 1 — Pixel Forensics & Vision Audit:** Combines **Error Level Analysis (ELA)** (`Pillow`) with **Gemini Multimodal Vision** to expose edited pixels, mismatched UI fonts, invalid 12-digit NPCI UTR numbers, and Date-to-UTR Julian day mismatches.
- **Duplicate Receipt Blocker:** Uses a persistent **SQLite** ledger to catch and block customers attempting to reuse old genuine payment screenshots.
- **Payee UPI ID & High-Value Guard:** Verifies that the receiver's VPA/name matches the merchant's account and triggers caution alerts on high-value transactions.
- **Fake Bank SMS & Link Shield:** Analyzes suspicious SMS/WhatsApp credit alerts for phishing links and non-official sender patterns.
- **Gate 2 — 100% Bank Statement Reconciliation:** Cross-matches extracted 12-digit UTRs against uploaded Bank Statement CSV/Excel files (`Pandas`) for mathematical verification.
- **Daily Khata & Cybercrime Evidence PDF:** Exports verified sales to Excel (`.xlsx`) for CA/Tally bookkeeping and generates printable Cybercrime Police Evidence PDFs (`ReportLab`) embedding original and ELA forensic images.

## 🛠️ Tech Stack
- **Frontend & Deployment:** Python, Streamlit, Streamlit Community Cloud
- **AI & Computer Vision:** Google Gemini API (`google-genai`), OpenCV, Pillow (ELA)
- **Data & Reporting:** Pandas, SQLite, OpenPyXL, ReportLab, Pydantic
-
