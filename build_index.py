
import json
import re
import math
from collections import Counter, defaultdict

with open("data/index.json", "r", encoding="utf-8") as file:
    documents = json.load(file)

inverted_index = defaultdict(dict)

total_documents = len(documents)
document_frequency = Counter()
document_data = []

total_document_length = 0

for doc_id, doc in enumerate(documents):

    title_words = re.findall(
        r"\b[a-z0-9]+\b",
        doc.get("title", "").lower()
    )

    content_words = re.findall(
        r"\b[a-z0-9]+\b",
        doc.get("content", "").lower()
    )

    title_counts = Counter(title_words)
    content_counts = Counter(content_words)

    title_positions = defaultdict(list)
    content_positions = defaultdict(list)

    for position, word in enumerate(title_words):
        title_positions[word].append(position)

    for position, word in enumerate(content_words):
        content_positions[word].append(position)

    all_words = set(title_counts) | set(content_counts)

    document_length = len(title_words) + len(content_words)
    total_document_length += document_length

    document_data.append({
        "title_counts": title_counts,
        "content_counts": content_counts,
        "title_positions": title_positions,
        "content_positions": content_positions,
        "all_words": all_words,
        "document_length": document_length
    })

    for word in all_words:
        document_frequency[word] += 1

average_document_length = (
    total_document_length / total_documents
    if total_documents > 0 else 0
)

for doc_id, data in enumerate(document_data):

    for word in data["all_words"]:

        tf_title = data["title_counts"][word]
        tf_content = data["content_counts"][word]

        df = document_frequency[word]

        idf = math.log(
            (total_documents + 1) / (df + 1)
        ) + 1

        title_score = tf_title * idf
        content_score = tf_content * idf

        inverted_index[word][str(doc_id)] = {
            "title": tf_title,
            "content": tf_content,
            "idf": round(idf, 4),
            "title_tfidf": round(title_score, 4),
            "content_tfidf": round(content_score, 4),
            "document_length": data["document_length"],
            "title_positions": data["title_positions"][word],
            "content_positions": data["content_positions"][word]
        }

index_data = {
    "total_documents": total_documents,
    "average_document_length": round(average_document_length, 4),
    "inverted_index": dict(inverted_index)
}

with open("data/inverted_index.json", "w", encoding="utf-8") as file:
    json.dump(
        index_data,
        file,
        indent=4,
        ensure_ascii=False
    )

print("Documents indexed:", total_documents)
print("Unique words:", len(inverted_index))
print("Average document length:", round(average_document_length, 2))
print("Word positions stored successfully!")
print("BM25 index rebuilt successfully!")
