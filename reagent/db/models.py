import json
from datetime import date, datetime, timedelta
from reagent.db.schema import get_conn
from reagent.config import DEADLINE_ALERT_DAYS


def save_property(address: str, attom_id: str | None, data: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO properties (address, attom_id, data)
            VALUES (?, ?, ?)
            ON CONFLICT(address) DO UPDATE SET
                attom_id = excluded.attom_id,
                data = excluded.data,
                fetched_at = CURRENT_TIMESTAMP
            """,
            (address, attom_id, json.dumps(data)),
        )


def get_property(address: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM properties WHERE address = ?", (address,)
        ).fetchone()
    if not row:
        return None
    return {"address": row["address"], "attom_id": row["attom_id"], "data": json.loads(row["data"]), "fetched_at": row["fetched_at"]}


def save_cma(address: str, report: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO cma_reports (property_address, report) VALUES (?, ?)",
            (address, json.dumps(report)),
        )


def get_latest_cma(address: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM cma_reports WHERE property_address = ? ORDER BY created_at DESC LIMIT 1",
            (address,),
        ).fetchone()
    if not row:
        return None
    return {"address": row["property_address"], "report": json.loads(row["report"]), "created_at": row["created_at"]}


def save_offer(address: str, offer_price: int, markdown_path: str, html_path: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO offers (property_address, offer_price, markdown_path, html_path) VALUES (?, ?, ?, ?)",
            (address, offer_price, markdown_path, html_path),
        )


def save_deadline(address: str, deadline_type: str, due_date: str, notes: str = "") -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO contract_deadlines (property_address, deadline_type, due_date, notes) VALUES (?, ?, ?, ?)",
            (address, deadline_type, due_date, notes),
        )
        return cur.lastrowid


def complete_deadline(deadline_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE contract_deadlines SET completed = 1 WHERE id = ?", (deadline_id,))


def get_upcoming_deadlines(days_ahead: int = DEADLINE_ALERT_DAYS) -> list[dict]:
    cutoff = (date.today() + timedelta(days=days_ahead)).isoformat()
    today = date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM contract_deadlines
            WHERE completed = 0 AND due_date >= ? AND due_date <= ?
            ORDER BY due_date ASC
            """,
            (today, cutoff),
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_deadlines(address: str | None = None) -> list[dict]:
    with get_conn() as conn:
        if address:
            rows = conn.execute(
                "SELECT * FROM contract_deadlines WHERE property_address = ? ORDER BY due_date ASC",
                (address,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM contract_deadlines WHERE completed = 0 ORDER BY due_date ASC"
            ).fetchall()
    return [dict(r) for r in rows]
