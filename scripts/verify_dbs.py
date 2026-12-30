"""Prints the exact PostgreSQL & MongoDB verification queries required by the Shramii assignment."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import text
from app.db.postgres import get_engine
from app.db.mongo import get_mongo_db, list_call_transcripts

SQL_SCHEDULE = """
SELECT
    t.tech_code,
    t.name AS technician,
    fs.scheduled_date,
    fs.slot_start,
    fs.slot_end,
    v.visit_code,
    c.name AS customer,
    fs.appliance_type,
    v.status,
    fs.one_line_reason
FROM final_schedule fs
JOIN technicians t ON t.id = fs.technician_id
JOIN visits v ON v.id = fs.visit_id
JOIN customers c ON c.id = fs.customer_id
ORDER BY t.tech_code, fs.slot_start;
"""


def main() -> None:
    print("=" * 72)
    print("POSTGRESQL — Tomorrow's Schedule by Technician")
    print("=" * 72)
    with get_engine().connect() as conn:
        rows = conn.execute(text(SQL_SCHEDULE)).mappings().all()
        for r in rows:
            print(
                f"  {r['tech_code']} ({r['technician']:13s}) | {r['slot_start']}-{r['slot_end']} | "
                f"{r['visit_code']} | {r['customer']:16s} | {r['appliance_type']:15s} | {r['status']}"
            )
        print(f"Total scheduled rows: {len(rows)}\n")

    print("=" * 72)
    print("MONGODB — Query: db.call_transcripts.find({ routed_to_human: true })")
    print("=" * 72)
    docs = list_call_transcripts(limit=3, routed_to_human=True)
    mdb = get_mongo_db()
    total_human = mdb.call_transcripts.count_documents({"routed_to_human": True})
    print(f"Total human-escalated transcript documents in MongoDB: {total_human}")
    if docs:
        print("\nSample saved document:")
        print(json.dumps(docs[0], indent=2, ensure_ascii=False)[:1800])


if __name__ == "__main__":
    main()
