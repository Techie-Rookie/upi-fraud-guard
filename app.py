import os
import streamlit as st
import pandas as pd
from PIL import Image
import database
import forensics
import reports

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="UPI Guard | Merchant Payment Forensics",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

database.init_db()

# --- CUSTOM FINTECH UI STYLING ---
st.markdown("""
<style>
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    .hero-box {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 1.5rem 2rem;
        margin-bottom: 1.5rem;
        color: #f8fafc;
    }
    .hero-title { font-size: 1.85rem; font-weight: 700; margin: 0; letter-spacing: -0.5px; }
    .hero-sub { color: #94a3b8; font-size: 0.98rem; margin-top: 0.35rem; margin-bottom: 0; }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.5rem;
    }
    .kpi-label { font-size: 0.78rem; font-weight: 600; color: #64748b; text-transform: uppercase; letter-spacing: 0.5px; }
    .kpi-value { font-size: 1.35rem; font-weight: 700; color: #0f172a; margin-top: 0.2rem; word-break: break-all; }
    .verdict-danger {
        background-color: #fef2f2;
        border-left: 6px solid #dc2626;
        border: 1px solid #fecaca;
        border-left-width: 6px;
        padding: 1.2rem 1.4rem;
        border-radius: 10px;
        color: #7f1d1d;
        margin-bottom: 1rem;
    }
    .verdict-warn {
        background-color: #fffbeb;
        border-left: 6px solid #d97706;
        border: 1px solid #fde68a;
        border-left-width: 6px;
        padding: 1.2rem 1.4rem;
        border-radius: 10px;
        color: #78350f;
        margin-bottom: 1rem;
    }
    .verdict-safe {
        background-color: #f0fdf4;
        border-left: 6px solid #16a34a;
        border: 1px solid #bbf7d0;
        border-left-width: 6px;
        padding: 1.2rem 1.4rem;
        border-radius: 10px;
        color: #14532d;
        margin-bottom: 1rem;
    }
    .verdict-title { font-size: 1.15rem; font-weight: 700; margin-bottom: 0.3rem; }
</style>
""", unsafe_allow_html=True)

# --- LOAD PERMANENT API KEY & SAVED MERCHANT SETTINGS ---
saved_api_key = ""
try:
    if "GEMINI_API_KEY" in st.secrets:
        saved_api_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    saved_api_key = os.environ.get("GEMINI_API_KEY", "")

saved_shop_name, saved_limit = database.get_merchant_settings()

# --- SIDEBAR SETTINGS ---
with st.sidebar:
    st.markdown("### 🛡️ Merchant Setup")
    if saved_api_key:
        st.success("🔑 Gemini API Key Loaded Automatically")
        api_key = saved_api_key
    else:
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            placeholder="Paste AIzaSy... key here",
            help="Save in .streamlit/secrets.toml so you never have to re-enter it"
        )

    expected_payee = st.text_input(
        "Your Shop Name / UPI ID (Optional)",
        value=saved_shop_name,
        placeholder="e.g., Sk Nasir Hossain or shop@okicici",
        help="Flags if a customer paid someone else's UPI ID"
    )
    high_value_limit = st.number_input(
        "High-Value Bank Check Alert (₹)",
        min_value=500,
        max_value=500000,
        value=int(saved_limit),
        step=500,
        help="Reminds you to verify directly in your bank app for large payments"
    )
    if st.button("💾 Save Merchant Settings", use_container_width=True):
        database.save_merchant_settings(expected_payee, high_value_limit)
        st.success("Saved! Remembered across refreshes.")

    st.divider()
    st.markdown("#### 🔒 Two-Gate Protection")
    st.caption(
        "**Gate 1 (Instant):** Detects edited pixels (ELA), fake UI fonts, "
        "invalid 12-digit UTRs, non-payment QRs, and reused screenshots.\n\n"
        "**Gate 2 (100% Proof):** Matches UTRs directly against your Bank Statement CSV."
    )

# --- HERO HEADER ---
header_shop_tag = f" — {saved_shop_name}" if saved_shop_name else ""
st.markdown(f"""
<div class="hero-box">
    <p class="hero-title">🛡️ UPI Guard{header_shop_tag}</p>
    <p class="hero-sub">Instant pixel-tampering detection, fake SMS shield, duplicate UTR blocking, and 100% bank reconciliation.</p>
</div>
""", unsafe_allow_html=True)

# --- LIVE KPI SUMMARY BAR ---
df_all = database.get_all_transactions()
total_scans = len(df_all)
flagged_count = len(df_all[df_all["status"].str.contains("HIGH RISK|DUPLICATE", na=False)]) if not df_all.empty else 0
verified_revenue = df_all[~df_all["status"].str.contains("HIGH RISK|DUPLICATE", na=False)]["amount"].sum() if not df_all.empty else 0.0
bank_confirmed = len(df_all[df_all["status"] == "Bank Verified (100%)"]) if not df_all.empty else 0

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Total Scans</div><div class="kpi-value">{total_scans}</div></div>', unsafe_allow_html=True)
with k2:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Fakes / Duplicates Caught</div><div class="kpi-value" style="color:#dc2626;">{flagged_count}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Bank Verified (100%)</div><div class="kpi-value" style="color:#16a34a;">{bank_confirmed}</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Clean Sales Value</div><div class="kpi-value">₹{verified_revenue:,.0f}</div></div>', unsafe_allow_html=True)

st.write("")

# --- MAIN NAVIGATION TABS ---
tab1, tab2, tab3, tab4 = st.tabs([
    "🔍 Gate 1: Screenshot Check",
    "💬 Fake Bank SMS Shield",
    "🏦 Gate 2: Bank Statement Matcher",
    "📒 Daily Khata & Evidence Export"
])

# ==============================================================================
# TAB 1: GATE 1 - SCREENSHOT FORENSICS & DUPLICATE CATCHER
# ==============================================================================
with tab1:
    col_upload, col_result = st.columns([1, 1.35], gap="large")

    with col_upload:
        st.subheader("Upload Customer Screenshot")
        uploaded_file = st.file_uploader(
            "Supports GPay, PhonePe, Paytm, BHIM & Bank Apps",
            type=["png", "jpg", "jpeg", "webp"]
        )
        if uploaded_file:
            img = Image.open(uploaded_file)
            st.image(img, caption="Uploaded Image", use_container_width=True)

    with col_result:
        st.subheader("Forensic Audit Verdict")
        if not uploaded_file:
            st.info("👈 Upload a UPI payment screenshot on the left to inspect pixels, UTR validity, and duplicate history.")
        else:
            qr_info = forensics.inspect_qr_code(img)
            if qr_info:
                st.info(f"ℹ️ **Non-Payment QR Code Detected:** This is a QR code containing `{qr_info['raw_data']}`, not a completed payment receipt.")
            elif not api_key:
                st.warning("⚠️ Please add your **Gemini API Key** in `.streamlit/secrets.toml` or the left sidebar.")
            else:
                if st.button("🚀 Run Forensic Scan", type="primary", use_container_width=True):
                    with st.spinner("Analyzing pixel compression (ELA), UI fonts, and 12-digit UTR..."):
                        try:
                            res = forensics.analyze_payment_screenshot(api_key, img, expected_payee)

                            if not res.get("is_receipt", True):
                                st.warning(f"🚫 **Not a Payment Receipt:** {res.get('reason', 'Please upload a valid UPI or bank payment screenshot.')}")
                            else:
                                utr = res["utr"]
                                dup_record = database.check_duplicate_utr(utr)

                                is_fake_or_dup = False
                                is_high_value = res["amount"] >= high_value_limit
                                final_status = res["verdict"]
                                final_reason = res["reason"]

                                if dup_record:
                                    prev_amt, prev_time, prev_status = dup_record
                                    is_fake_or_dup = True
                                    final_status = "HIGH RISK: DUPLICATE SCREENSHOT"
                                    final_reason = (
                                        f"REUSED UTR ALERT! UTR {utr} (₹{prev_amt:,.2f}) was already scanned on "
                                        f"{prev_time} (Status: {prev_status}). Do NOT accept this receipt again."
                                    )
                                elif "HIGH RISK" in res["verdict"]:
                                    is_fake_or_dup = True

                                if not dup_record:
                                    database.save_transaction(
                                        utr=utr,
                                        amount=res["amount"],
                                        payee_vpa=res["payee"],
                                        app_name=res["app_name"],
                                        status=final_status,
                                        risk_reason=final_reason
                                    )

                                if is_fake_or_dup:
                                    st.markdown(f"""
                                    <div class="verdict-danger">
                                        <div class="verdict-title">🚨 {final_status}</div>
                                        <div>{final_reason}</div>
                                    </div>
                                    """, unsafe_allow_html=True)
                                elif is_high_value:
                                    st.markdown(f"""
                                    <div class="verdict-warn">
                                        <div class="verdict-title">⚠️ HIGH-VALUE PAYMENT (₹{res['amount']:,.2f}) — CONFIRM IN BANK APP</div>
                                        <div>{final_reason} Because this amount is ₹{high_value_limit:,.0f} or higher, verify your bank balance before releasing goods.</div>
                                    </div>
                                    """, unsafe_allow_html=True)
                                else:
                                    st.markdown(f"""
                                    <div class="verdict-safe">
                                        <div class="verdict-title">✅ {final_status}</div>
                                        <div>{final_reason}</div>
                                    </div>
                                    """, unsafe_allow_html=True)

                                m1, m2, m3 = st.columns(3)
                                with m1:
                                    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Amount</div><div class="kpi-value">₹{res["amount"]:,.2f}</div></div>', unsafe_allow_html=True)
                                with m2:
                                    st.markdown(f'<div class="kpi-card"><div class="kpi-label">12-Digit UTR</div><div class="kpi-value" style="font-size:1.15rem;">{utr}</div></div>', unsafe_allow_html=True)
                                with m3:
                                    st.markdown(f'<div class="kpi-card"><div class="kpi-label">App Detected</div><div class="kpi-value" style="font-size:1.15rem;">{res["app_name"]}</div></div>', unsafe_allow_html=True)

                                st.caption(f"**Receiver / Payee Shown:** {res['payee']}")

                                st.markdown("#### 🔬 Pixel Tampering Map (Error Level Analysis)")
                                st.caption("Bright glowing outlines around numbers or text indicate regions edited after the screenshot was taken.")
                                e1, e2 = st.columns(2)
                                e1.image(img, caption="Original Image", use_container_width=True)
                                e2.image(res["ela_image"], caption="ELA Pixel Map", use_container_width=True)

                                if is_fake_or_dup:
                                    st.divider()
                                    pdf_bytes = reports.generate_cybercrime_pdf(
                                        original_img=img,
                                        ela_img=res["ela_image"],
                                        utr=utr,
                                        amount=res["amount"],
                                        app_name=res["app_name"],
                                        payee=res["payee"],
                                        reason=final_reason
                                    )
                                    st.download_button(
                                        label="📄 Download Cybercrime Police Evidence PDF",
                                        data=pdf_bytes,
                                        file_name=f"Fraud_Evidence_UTR_{utr}.pdf",
                                        mime="application/pdf",
                                        use_container_width=True
                                    )

                        except Exception as e:
                            st.error(f"Scan error: {str(e)}. Please check your API key or try a clearer image.")

# ==============================================================================
# TAB 2: FAKE BANK SMS & WHATSAPP LINK SHIELD
# ==============================================================================
with tab2:
    st.subheader("💬 Fake Bank SMS & WhatsApp Payment Link Detector")
    st.write("Paste any suspicious SMS or WhatsApp message claiming a bank credit, refund, or cashback link.")

    if "sms_demo_text" not in st.session_state:
        st.session_state.sms_demo_text = ""

    b1, b2, _ = st.columns([1, 1, 2])
    with b1:
        if st.button("🧪 Load Sample Scam SMS", use_container_width=True):
            st.session_state.sms_demo_text = "From +919823011223: Dear Customer, Rs.15,000.00 credited to your SBI A/c XX4321 via UPI Ref 409182736451. Click http://sbi-kyc-claim.xyz to accept money."
    with b2:
        if st.button("✅ Load Sample Genuine SMS", use_container_width=True):
            st.session_state.sms_demo_text = "VM-HDFCBK: Rs 450.00 credited to A/c **1234 on 20-12-26 by UPI Ref No 635412987654. Avl Bal: Rs 18,450.00."

    sms_input = st.text_area(
        "Paste Message Here",
        value=st.session_state.sms_demo_text,
        placeholder="e.g., Rs. 5000.00 credited to your A/c via UPI. Click bit.ly/claim-upi to approve...",
        height=115
    )
    if st.button("🔎 Check Message for Scam", type="primary"):
        if not api_key:
            st.warning("⚠️ Please save your Gemini API Key in `.streamlit/secrets.toml` first.")
        elif not sms_input.strip():
            st.info("Please paste a message above to analyze.")
        else:
            with st.spinner("Checking message for phishing and fake bank sender patterns..."):
                try:
                    sms_res = forensics.analyze_scam_message(api_key, sms_input)
                    if sms_res.is_scam:
                        st.markdown(f"""
                        <div class="verdict-danger">
                            <div class="verdict-title">🚨 {sms_res.risk_level}</div>
                            <div>{sms_res.explanation}</div>
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.markdown(f"""
                        <div class="verdict-safe">
                            <div class="verdict-title">✅ {sms_res.risk_level}</div>
                            <div>{sms_res.explanation}</div>
                        </div>
                        """, unsafe_allow_html=True)
                except Exception as e:
                    st.error(f"Analysis failed: {str(e)}")

# ==============================================================================
# TAB 3: GATE 2 - 100% BANK STATEMENT CSV RECONCILIATION
# ==============================================================================
with tab3:
    st.subheader("🏦 End-of-Day Bank Statement UTR Cross-Check")
    st.write(
        "Even when SMS alerts are delayed or registered to another phone, matching your bank statement CSV "
        "gives **100% mathematical proof** of which scanned screenshots actually settled in your account."
    )

    sample_utrs = df_all["utr"].tolist()[:2] if not df_all.empty else ["318129955340", "635498712340"]
    sample_bank_df = pd.DataFrame({
        "Date": ["20-12-2026"] * len(sample_utrs),
        "Narration": [f"UPI/CR/{u}/CUSTOMER/OKICICI" for u in sample_utrs],
        "Credit_INR": [50000.00, 1200.00][:len(sample_utrs)]
    })
    st.download_button(
        label="🧪 Download Sample Bank Statement CSV (To Test Gate 2)",
        data=sample_bank_df.to_csv(index=False).encode("utf-8"),
        file_name="sample_bank_statement.csv",
        mime="text/csv"
    )

    st.divider()
    bank_file = st.file_uploader("Upload Bank Statement (CSV or Excel)", type=["csv", "xlsx"])

    if bank_file:
        try:
            bank_df = pd.read_csv(bank_file) if bank_file.name.endswith(".csv") else pd.read_excel(bank_file)
            st.write("**Preview of Uploaded Bank Statement:**")
            st.dataframe(bank_df.head(5), use_container_width=True)

            if st.button("🔄 Match Bank UTRs Against Scanned Screenshots", type="primary"):
                bank_utrs = reports.extract_utrs_from_bank_csv(bank_df)
                if not bank_utrs:
                    st.warning("No 12-digit UTR numbers were found in this file.")
                else:
                    matched_count = database.mark_bank_verified(bank_utrs)
                    st.success(f"✅ Found **{len(bank_utrs)}** UPI references in your bank file and confirmed **{matched_count}** scanned receipt(s) as **100% Bank Verified**!")
                    st.rerun()
        except Exception as e:
            st.error(f"Could not read bank file: {str(e)}")

# ==============================================================================
# TAB 4: DAILY SALES KHATA & EXPORT
# ==============================================================================
with tab4:
    st.subheader("📒 Daily Sales Khata & Audit Log")
    latest_df = database.get_all_transactions()

    if latest_df.empty:
        st.info("No screenshots scanned yet. Scan your first receipt in Tab 1 to populate your Daily Khata!")
    else:
        c_table, c_chart = st.columns([2, 1], gap="medium")
        with c_table:
            st.dataframe(latest_df, use_container_width=True, hide_index=True)
        with c_chart:
            st.markdown("**Scan Status Breakdown**")
            status_counts = latest_df["status"].value_counts()
            st.bar_chart(status_counts)

        col_dl, col_reset, _ = st.columns([1.2, 1, 1.5])
        with col_dl:
            excel_data = reports.export_khata_excel(latest_df)
            st.download_button(
                label="📥 Download Daily Khata (.xlsx)",
                data=excel_data,
                file_name="Daily_UPI_Khata.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True
            )
        with col_reset:
            if st.button("🗑️ Clear / Reset Demo Data", use_container_width=True):
                database.clear_all_transactions()
                st.rerun()