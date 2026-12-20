import sqlite3
from datetime import datetime
import pandas as pd

DB_NAME = "upi_guard.db"

def init_db():
    """Creates the transactions and merchant_settings tables if they do not exist."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            utr TEXT PRIMARY KEY,
            amount REAL,
            payee_vpa TEXT,
            app_name TEXT,
            status TEXT,
            risk_reason TEXT,
            scanned_at TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS merchant_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            shop_name TEXT,
            high_value_limit REAL
        )
    """)
    cursor.execute("""
        INSERT OR IGNORE INTO merchant_settings (id, shop_name, high_value_limit)
        VALUES (1, '', 10000.0)
    """)
    conn.commit()
    conn.close()

def get_merchant_settings() -> tuple[str, float]:
    """Loads saved shop name/UPI ID and high-value alert threshold."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT shop_name, high_value_limit FROM merchant_settings WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return row[0] or "", float(row[1] or 10000.0)
    return "", 10000.0

def save_merchant_settings(shop_name: str, high_value_limit: float):
    """Saves shop name/UPI ID permanently so it survives browser refreshes."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE merchant_settings SET shop_name = ?, high_value_limit = ? WHERE id = 1",
        (shop_name.strip(), float(high_value_limit))
    )
    conn.commit()
    conn.close()

def check_duplicate_utr(utr: str):
    """Checks if a 12-digit UTR has already been scanned before."""
    if not utr or utr == "UNKNOWN":
        return None
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT amount, scanned_at, status FROM transactions WHERE utr = ?",
        (utr.strip(),)
    )
    row = cursor.fetchone()
    conn.close()
    return row

def save_transaction(utr: str, amount: float, payee_vpa: str, app_name: str, status: str, risk_reason: str):
    """Saves a scanned transaction into the local SQLite database."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT OR REPLACE INTO transactions (utr, amount, payee_vpa, app_name, status, risk_reason, scanned_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (utr.strip(), amount, payee_vpa, app_name, status, risk_reason, now))
    conn.commit()
    conn.close()

def mark_bank_verified(bank_utrs: list):
    """Marks transactions as 100% Bank Verified when matched against the Bank CSV."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    matched_count = 0
    for utr in bank_utrs:
        clean_utr = str(utr).strip()
        cursor.execute(
            "UPDATE transactions SET status = 'Bank Verified (100%)' WHERE utr = ?",
            (clean_utr,)
        )
        matched_count += cursor.rowcount
    conn.commit()
    conn.close()
    return matched_count

def get_all_transactions() -> pd.DataFrame:
    """Fetches all scanned transactions for the Daily Khata table and Excel export."""
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM transactions ORDER BY scanned_at DESC", conn)
    conn.close()
    return df

def clear_all_transactions():
    """Clears all scanned records so you can start a fresh demo anytime."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions")
    conn.commit()
    conn.close()