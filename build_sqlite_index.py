import json
import sqlite3
import os
from pathlib import Path

SOURCE = Path("data/inverted_index.json")
OUTPUT = Path("data/searchx_index.sqlite3")
TEMP = Path("data/searchx_index.tmp.sqlite3")

if not SOURCE.exists():
    raise FileNotFoundError(SOURCE)

if OUTPUT.exists():
    raise FileExistsError(
        f"{OUTPUT} already exists. Existing database will not be overwritten."
    )

print("Reading original JSON index...")

with SOURCE.open("r", encoding="utf-8") as f:
    data = json.load(f)

inverted_index = data["inverted_index"]

if not inverted_index:
    raise ValueError("Original inverted index is empty.")

if TEMP.exists():
    TEMP.unlink()

connection = sqlite3.connect(TEMP)
cursor = connection.cursor()

cursor.execute("PRAGMA journal_mode=OFF")
cursor.execute("PRAGMA synchronous=OFF")
cursor.execute("PRAGMA temp_store=MEMORY")

cursor.execute("""
CREATE TABLE metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE terms (
    word TEXT PRIMARY KEY,
    document_frequency INTEGER NOT NULL
) WITHOUT ROWID
""")

cursor.execute("""
CREATE TABLE postings (
    word TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    title_tf INTEGER NOT NULL,
    content_tf INTEGER NOT NULL,
    document_length INTEGER NOT NULL,
    title_positions TEXT NOT NULL,
    content_positions TEXT NOT NULL,
    PRIMARY KEY (word, doc_id)
) WITHOUT ROWID
""")

cursor.executemany(
    "INSERT INTO metadata VALUES (?, ?)",
    [
        ("total_documents", str(data["total_documents"])),
        ("average_document_length", str(data["average_document_length"]))
    ]
)

batch = []
total_postings = 0

print("Converting postings into SQLite...")

for word, documents in inverted_index.items():

    cursor.execute(
        "INSERT INTO terms VALUES (?, ?)",
        (word, len(documents))
    )

    for doc_id, posting in documents.items():

        batch.append((
            word,
            int(doc_id),
            posting.get("title", 0),
            posting.get("content", 0),
            posting.get("document_length", 0),
            json.dumps(posting.get("title_positions", [])),
            json.dumps(posting.get("content_positions", []))
        ))

        total_postings += 1

        if len(batch) >= 10000:
            cursor.executemany(
                "INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?, ?)",
                batch
            )
            batch.clear()

if batch:
    cursor.executemany(
        "INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?, ?)",
        batch
    )

connection.commit()

cursor.execute("SELECT COUNT(*) FROM terms")
term_count = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM postings")
posting_count = cursor.fetchone()[0]

connection.close()

if term_count != len(inverted_index):
    raise RuntimeError("Term count verification failed.")

if posting_count != total_postings:
    raise RuntimeError("Posting count verification failed.")

os.replace(TEMP, OUTPUT)

print("\n=== SQLITE INDEX CREATED ===")
print("Documents:", data["total_documents"])
print("Unique words:", term_count)
print("Postings:", posting_count)
print("Database size:", round(OUTPUT.stat().st_size / (1024 * 1024), 2), "MB")
print("Original JSON preserved:", SOURCE.exists())
print("New database:", OUTPUT)
