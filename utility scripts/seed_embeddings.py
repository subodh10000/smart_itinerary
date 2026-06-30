import json
import time
from openai import OpenAI
from supabase import create_client

from neptou_api.config import OPENAI_API_KEY, SUPABASE_URL, SUPABASE_KEY

# Clients
openai = OpenAI(api_key=OPENAI_API_KEY)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

#JSON data 
with open("utility scripts/nepal_contacts_validated.json", encoding="utf-8") as f:
    data = [json.loads(line) for line in f if line.strip()]

print(f"Seeding {len(data)} records into emergency_contacts_rag...")

success_count = 0
error_count = 0

for i, record in enumerate(data):
    try:
        meta = record.get("metadata", {})

        # Generate embedding from the text field
        response = openai.embeddings.create(
            model="text-embedding-3-small",
            input=record["text"]
        )
        embedding = response.data[0].embedding

        # Insert into Supabase
        supabase.table("emergency_contacts_rag").insert({
            "organization": meta.get("organization", ""),
            "category": meta.get("category", ""),
            "sub_category": meta.get("sub_category", ""),
            "province": meta.get("province", ""),
            "district": meta.get("district", ""),
            "municipality": meta.get("municipality", ""),
            "phone": meta.get("phone", ""),
            "address": meta.get("address", ""),
            "latitude": float(meta["latitude"]) if meta.get("latitude") else None,
            "longitude": float(meta["longitude"]) if meta.get("longitude") else None,
            "verified": meta.get("verified", ""),
            "rag_chunk": record["text"],
            "embedding": embedding
        }).execute()

        success_count += 1
        print(f"[{i+1}/{len(data)}] ✓ {meta.get('organization', 'Unknown')}")
        time.sleep(0.1)

    except Exception as e:
        error_count += 1
        print(f"[{i+1}/{len(data)}] ✗ Error on {meta.get('organization', 'Unknown')}: {e}")

print(f"\nDone! {success_count} seeded successfully, {error_count} errors.")