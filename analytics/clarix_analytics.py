"""
ClariX Decision Analytics & Root Cause Analysis Pipeline
--------------------------------------------------------
Assigned Stack: Python, Pandas, NumPy, SQL (sqlite3)

Populates an in-memory/local SQLite database using analytics/schema.sql with
the clearly labelled ClariX temporary demonstration dataset (including the
Tanglish showcase case CLX-2041), executes SQL aggregations, computes
NumPy risk metrics (mean, std, p95), and exports JSON suitable for the
Admin Dashboard Recharts views once connected to the team's Flask REST API.
"""

import json
import sqlite3
from pathlib import Path
import numpy as np

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
OUTPUT_PATH = BASE_DIR / "sample_analytics_report.json"

SEED_REQUESTS = [
    ("CLX-2041", "ORD-88941", "Arjun Karthik", "NovaMart Retail", "AeroSound Pro Wireless Headset", "WhatsApp", "Tamil-English",
     "Enakku refund venam. Replacement mattum podhum. Office address ku deliver pannunga.", "2026-12-26T18:10:00Z"),
    ("CLX-2042", "ORD-88918", "Meera Sundaram", "SkyLine Electronics", "LumiDock USB-C Hub", "Web Chat", "English",
     "Please cancel the warranty add-on only and keep my main USB-C hub order active.", "2026-12-26T15:20:00Z"),
    ("CLX-2043", "ORD-88877", "Vikramaditya Rao", "FreshCart Direct", "Monthly Organic Grocery Box", "Email", "Hindi-English",
     "Delivery Sunday morning ko chahiye, evening nahi. Dairy items skip mat karna.", "2026-12-26T12:05:00Z"),
    ("CLX-2044", "ORD-88902", "Nandini Iyer", "Aura Apparel", "Tailored Linen Blazer", "In-App", "English",
     "The sleeve feels tight. Can we fix it or send another one soon?", "2026-12-26T10:30:00Z"),
    ("CLX-2045", "ORD-88861", "Siddharth Verma", "PulseCare Pharma", "Smart Digital BP Monitor", "Voice", "English",
     "Please do not cancel my order. Just update the invoice GST number.", "2026-12-25T16:40:00Z"),
    ("CLX-2046", "ORD-88844", "Harish Balaji", "SkyLine Electronics", "ZenBook Cooling Pad X2", "WhatsApp", "Tamil-English",
     "Store credit venda, direct bank refund mattum kudunga.", "2026-12-25T13:15:00Z"),
]

SEED_RECEIPTS = [
    ("RCP-7741", "CLX-2041", "confirmed", 98.4, "Replacement; Office Delivery", "Refund; Store Credit", "Office — Olympia Tech Park", "2026-12-26T18:14:35Z"),
    ("RCP-7738", "CLX-2042", "confirmed", 96.2, "Cancel warranty only", "Cancel main hub order", "Home — Adyar, Chennai", "2026-12-26T15:22:40Z"),
    ("RCP-7731", "CLX-2043", "confirmed", 91.5, "Sunday morning slot", "Evening slot; Drop dairy", "Indiranagar, Bengaluru", "2026-12-26T12:18:02Z"),
    ("RCP-7726", "CLX-2044", "pending_confirmation", 62.3, "Exchange or alteration", "Unconfirmed", "T. Nagar, Chennai", None),
    ("RCP-7719", "CLX-2045", "confirmed", 97.9, "Update GST invoice", "Cancel order", "Koramangala, Bengaluru", "2026-12-25T16:42:05Z"),
    ("RCP-7712", "CLX-2046", "confirmed", 97.1, "Direct bank refund", "Store credit", "Velachery, Chennai", "2026-12-25T13:17:20Z"),
]

SEED_DECISIONS = [
    ("DEC-1", "CLX-2041", "BLOCK", 96.0, "Rejected Action Override", "Agent proposed REFUND despite confirmed no-refund receipt.", "2026-12-26T18:45:02Z"),
    ("DEC-2", "CLX-2042", "APPROVE", 8.0, None, "Partial warranty cancel matched receipt.", "2026-12-26T15:40:03Z"),
    ("DEC-3", "CLX-2043", "REVIEW", 54.0, "Delivery Slot Drift", "Proposed 11AM-2PM exceeds confirmed 7AM-10AM.", "2026-12-26T13:55:05Z"),
    ("DEC-4", "CLX-2044", "CLARIFY", 38.0, "Ambiguous Customer Phrasing", "Customer intent unclear between exchange and alteration.", "2026-12-26T10:55:04Z"),
    ("DEC-5", "CLX-2045", "APPROVE", 4.0, None, "GST invoice update matched receipt.", "2026-12-25T17:00:02Z"),
    ("DEC-6", "CLX-2046", "BLOCK", 93.0, "Rejected Action Override", "Macro proposed wallet store credit against refusal.", "2026-12-25T13:55:02Z"),
]

SEED_ESCALATIONS = [
    ("ESC-9012", "CLX-2041", "CRITICAL", "Karthikeyan V.", "Open Review", "2026-12-26T18:46:10Z"),
    ("ESC-9009", "CLX-2043", "MEDIUM", "Suresh B.", "Pending Decision", "2026-12-26T14:02:00Z"),
    ("ESC-9004", "CLX-2046", "HIGH", "Nitin S.", "Open Review", "2026-12-25T14:00:00Z"),
]


def run_analytics():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.executemany("INSERT INTO customer_requests VALUES (?,?,?,?,?,?,?,?,?)", SEED_REQUESTS)
    conn.executemany("INSERT INTO intent_receipts VALUES (?,?,?,?,?,?,?,?)", SEED_RECEIPTS)
    conn.executemany("INSERT INTO verification_decisions VALUES (?,?,?,?,?,?,?)", SEED_DECISIONS)
    conn.executemany("INSERT INTO escalations VALUES (?,?,?,?,?,?)", SEED_ESCALATIONS)

    cur = conn.cursor()

    # SQL view queries
    decision_rows = cur.execute("SELECT decision, total_cases, avg_risk_score, max_risk_score FROM v_decision_summary").fetchall()
    root_cause_rows = cur.execute("SELECT root_cause, incident_count FROM v_root_cause_breakdown").fetchall()
    risk_scores = np.array([row[0] for row in cur.execute("SELECT risk_score FROM verification_decisions").fetchall()], dtype=float)
    company_rows = cur.execute("""
        SELECT r.company_name,
               COUNT(*) AS total_requests,
               SUM(CASE WHEN d.decision = 'APPROVE' THEN 1 ELSE 0 END) AS approved,
               SUM(CASE WHEN d.decision = 'BLOCK' THEN 1 ELSE 0 END) AS blocked,
               ROUND(AVG(ir.confidence), 2) AS avg_confidence
        FROM customer_requests r
        JOIN verification_decisions d ON r.request_id = d.request_id
        JOIN intent_receipts ir ON r.request_id = ir.request_id
        GROUP BY r.company_name
        ORDER BY total_requests DESC
    """).fetchall()

    pandas_summary = None
    if HAS_PANDAS:
        df = pd.read_sql_query("""
            SELECT r.request_id, r.company_name, r.language_tag, d.decision, d.risk_score, ir.confidence
            FROM customer_requests r
            JOIN verification_decisions d ON r.request_id = d.request_id
            JOIN intent_receipts ir ON r.request_id = ir.request_id
        """, conn)
        pandas_summary = {
            "rows": int(len(df)),
            "decision_share_pct": (df["decision"].value_counts(normalize=True) * 100).round(1).to_dict(),
            "mean_confidence_by_lang": df.groupby("language_tag")["confidence"].mean().round(2).to_dict(),
        }

    report = {
        "note": "Temporary mock analytics report generated from analytics/schema.sql",
        "engine": {
            "sql": "sqlite3",
            "numpy": np.__version__,
            "pandas_active": HAS_PANDAS,
        },
        "kpis": {
            "total_requests": len(SEED_REQUESTS),
            "total_escalations": len(SEED_ESCALATIONS),
            "risk_mean": round(float(np.mean(risk_scores)), 2),
            "risk_std": round(float(np.std(risk_scores)), 2),
            "risk_p95": round(float(np.percentile(risk_scores, 95)), 2),
        },
        "decisions": [
            {"decision": d, "total_cases": c, "avg_risk_score": a, "max_risk_score": m}
            for d, c, a, m in decision_rows
        ],
        "root_causes": [
            {"root_cause": rc, "incident_count": cnt}
            for rc, cnt in root_cause_rows
        ],
        "company_performance": [
            {
                "company": comp,
                "total_requests": tot,
                "approved": app,
                "blocked": blk,
                "avg_confidence": conf,
            }
            for comp, tot, app, blk, conf in company_rows
        ],
    }
    if pandas_summary:
        report["pandas_summary"] = pandas_summary

    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    conn.close()
    print(f"ClariX analytics report written to {OUTPUT_PATH}")
    print(json.dumps(report["kpis"], indent=2))
    if not HAS_PANDAS:
        print("Note: pandas not installed in current Python environment. Install via `pip install -r analytics/requirements.txt` to enable DataFrame summary.")


if __name__ == "__main__":
    run_analytics()
