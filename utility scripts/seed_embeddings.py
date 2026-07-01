"""One-off: embed the validated Nepal emergency contacts and seed them into
the `emergency_contacts_rag` table.

Reworked for the single-Postgres-DB architecture: the Supabase SDK was removed
in the relink (PR #4), so this writes via psycopg2 against DATABASE_URL — the
same connection the app uses — instead of `supabase.table(...).insert(...)`.

Run manually (not imported by the app), and only when re-seeding is needed:
    OPENAI_API_KEY=... DATABASE_URL=... python3 "utility scripts/seed_embeddings.py"
Requires OPENAI_API_KEY (embeddings) and DATABASE_URL (target DB).
"""

import json
import time

import psycopg2
from openai import OpenAI

from neptou_api.config import DATABASE_URL, OPENAI_API_KEY

# Clients — this is a standalone script, so eager construction is fine here
# (unlike database.py, which is imported before env validation runs).
openai = OpenAI(api_key=OPENAI_API_KEY)
conn = psycopg2.connect(DATABASE_URL)

# JSON data (one JSON object per line)
with open("utility scripts/nepal_contacts_validated.json", encoding="utf-8") as f:
    data = [json.loads(line) for line in f if line.strip()]

print(f"Seeding {len(data)} records into emergency_contacts_rag...")

success_count = 0
error_count = 0

for i, record in enumerate(data):
    meta = record.get("metadata", {})
    try:
        # Generate embedding from the text field
        response = openai.embeddings.create(
            model="text-embedding-3-small",
            input=record["text"],
        )
        embedding = response.data[0].embedding
        # pgvector accepts a bracketed, comma-separated string cast to ::vector.
        embedding_literal = "[" + ",".join(str(float(x)) for x in embedding) + "]"

        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO emergency_contacts_rag
                    (organization, category, sub_category, province, district,
                     municipality, phone, address, latitude, longitude,
                     verified, rag_chunk, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                """,
                (
                    meta.get("organization", ""),
                    meta.get("category", ""),
                    meta.get("sub_category", ""),
                    meta.get("province", ""),
                    meta.get("district", ""),
                    meta.get("municipality", ""),
                    meta.get("phone", ""),
                    meta.get("address", ""),
                    float(meta["latitude"]) if meta.get("latitude") else None,
                    float(meta["longitude"]) if meta.get("longitude") else None,
                    meta.get("verified", ""),
                    record["text"],
                    embedding_literal,
                ),
            )
        conn.commit()

        success_count += 1
        print(f"[{i+1}/{len(data)}] ✓ {meta.get('organization', 'Unknown')}")
        time.sleep(0.1)

    except Exception as e:
        conn.rollback()
        error_count += 1
        print(f"[{i+1}/{len(data)}] ✗ Error on {meta.get('organization', 'Unknown')}: {e}")

conn.close()
print(f"\nDone! {success_count} seeded successfully, {error_count} errors.")
