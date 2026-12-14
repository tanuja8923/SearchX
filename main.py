
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
import json
import os
import re
import math
import time
from functools import lru_cache
import difflib
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from dotenv import load_dotenv
from tavily import TavilyClient
import sqlite3

load_dotenv()

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
tavily_client = TavilyClient(api_key=TAVILY_API_KEY) if TAVILY_API_KEY else None

_TAVILY_CACHE = {}
_TAVILY_CACHE_TTL = 300

def cached_tavily_search(query, **kwargs):
    if not tavily_client:
        return {"results": []}

    cache_key = (query, json.dumps(kwargs, sort_keys=True, default=str))
    now = time.monotonic()

    cached = _TAVILY_CACHE.get(cache_key)
    if cached and now - cached["time"] < _TAVILY_CACHE_TTL:
        return cached["data"]

    response = tavily_client.search(query, **kwargs)

    if len(_TAVILY_CACHE) >= 256:
        _TAVILY_CACHE.clear()

    _TAVILY_CACHE[cache_key] = {
        "time": now,
        "data": response
    }
    return response

app = FastAPI(title="SearchX")

INDEX_FILE = "data/index.json"
INVERTED_INDEX_FILE = "data/inverted_index.json"
SQLITE_INDEX_FILE = "data/searchx_index.sqlite3"

K1 = 1.5
B = 0.75
TITLE_WEIGHT = 2


def normalize_url(url):
    """Normalize URLs to identify duplicate pages safely."""
    try:
        parsed = urlsplit(url.strip())

        scheme = parsed.scheme.lower() or "https"
        hostname = (parsed.hostname or "").lower()

        if not hostname:
            return ""

        if hostname.startswith("www."):
            hostname = hostname[4:]

        port = parsed.port
        netloc = hostname

        if port and not (
            (scheme == "https" and port == 443)
            or (scheme == "http" and port == 80)
        ):
            netloc = f"{hostname}:{port}"

        path = parsed.path.rstrip("/") or "/"

        tracking_params = {
            "utm_source", "utm_medium", "utm_campaign",
            "utm_term", "utm_content", "fbclid", "gclid"
        }

        query_params = [
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if key.lower() not in tracking_params
        ]

        normalized_query = urlencode(sorted(query_params))

        return urlunsplit((
            scheme, netloc, path, normalized_query, ""
        ))

    except (ValueError, AttributeError):
        return url.strip().lower()


def search_external_web(query):
    if not tavily_client:
        return []

    try:
        response = cached_tavily_search(
            query,
            search_depth="basic",
            max_results=10
        )

        external_results = []

        for item in response.get("results", []):
            external_results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "score": round(float(item.get("score", 0)), 4),
                "source": "web"
            })

        return external_results

    except Exception as error:
        print(f"Tavily search error: {error}")
        return []


@lru_cache(maxsize=1)
def load_documents():
    if not os.path.exists(INDEX_FILE):
        return []

    with open(INDEX_FILE, "r", encoding="utf-8") as file:
        return json.load(file)



@lru_cache(maxsize=1)
def load_sqlite_metadata():
    if not os.path.exists(SQLITE_INDEX_FILE):
        raise FileNotFoundError(f"SQLite index not found: {SQLITE_INDEX_FILE}")
    with sqlite3.connect(SQLITE_INDEX_FILE) as connection:
        return dict(connection.execute("SELECT key, value FROM metadata").fetchall())


@lru_cache(maxsize=1)
def load_sqlite_vocabulary():
    with sqlite3.connect(SQLITE_INDEX_FILE) as connection:
        return tuple(row[0] for row in connection.execute("SELECT word FROM terms").fetchall())


def get_sqlite_postings(words):
    result = {}
    with sqlite3.connect(SQLITE_INDEX_FILE) as connection:
        for word in words:
            rows = connection.execute(
                """SELECT doc_id, title_tf, content_tf, document_length,
                          title_positions, content_positions
                   FROM postings WHERE word = ?""",
                (word,)
            ).fetchall()
            result[word] = {
                str(doc_id): {
                    "title": title_tf,
                    "content": content_tf,
                    "document_length": document_length,
                    "title_positions": json.loads(title_positions),
                    "content_positions": json.loads(content_positions)
                }
                for doc_id, title_tf, content_tf, document_length,
                    title_positions, content_positions in rows
            }
    return result


def normalize_text(text):
    words = re.findall(r"\b[a-z0-9]+\b", text.lower())
    return " ".join(words)


def correct_spelling(query, vocabulary):
    words = normalize_text(query).split()
    known_words = set(vocabulary)

    corrected_words = []

    for word in words:
        if word in known_words or len(word) < 4:
            corrected_words.append(word)
            continue

        matches = difflib.get_close_matches(
            word,
            known_words,
            n=1,
            cutoff=0.90
        )

        corrected_words.append(matches[0] if matches else word)

    return " ".join(corrected_words)


def generate_smart_snippet(content, query_words, max_length=250):
    sentences = re.split(r'(?<=[.!?])\s+', content)

    best_sentence = ""
    best_score = 0

    navigation_words = {
        "home", "about", "contact", "menu",
        "search", "skip", "content", "domains",
        "protocols", "numbers", "login", "sign"
    }

    for sentence in sentences:

        sentence = re.sub(r'\s+', ' ', sentence).strip()

        words = re.findall(
            r"\b[a-z0-9]+\b",
            sentence.lower()
        )

        if len(words) < 8:
            continue

        if len(words) <= 15 and all(
            word in navigation_words for word in words
        ):
            continue

        sentence_words = set(words)

        matched_words = sum(
            1 for word in query_words
            if word in sentence_words
        )

        if matched_words == 0:
            continue

        score = matched_words * 10

        if len(words) >= 12:
            score += 2

        if len(sentence) > max_length:
            score -= 1

        if score > best_score:
            best_score = score
            best_sentence = sentence

    if not best_sentence:
        best_sentence = content[:max_length]

    if len(best_sentence) > max_length:
        best_sentence = (
            best_sentence[:max_length].rsplit(" ", 1)[0] + "..."
        )

    return best_sentence

def highlight_query_words(text, query_words):
    escaped_text = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )

    for word in sorted(query_words, key=len, reverse=True):
        pattern = re.compile(
            r"\b(" + re.escape(word) + r")\b",
            re.IGNORECASE
        )

        escaped_text = pattern.sub(
            r"<mark>\1</mark>",
            escaped_text
        )

    return escaped_text

def calculate_proximity(positions_by_word):
    if len(positions_by_word) < 2:
        return 0

    if any(not positions for positions in positions_by_word.values()):
        return 0

    position_entries = []

    for word, positions in positions_by_word.items():
        for position in positions:
            position_entries.append((position, word))

    position_entries.sort()

    word_counts = {}
    left = 0
    minimum_span = float("inf")
    required_words = len(positions_by_word)

    for right in range(len(position_entries)):

        right_position, right_word = position_entries[right]

        word_counts[right_word] = (
            word_counts.get(right_word, 0) + 1
        )

        while len(word_counts) == required_words:

            left_position, left_word = position_entries[left]

            span = right_position - left_position
            minimum_span = min(minimum_span, span)

            word_counts[left_word] -= 1

            if word_counts[left_word] == 0:
                del word_counts[left_word]

            left += 1

    if minimum_span == float("inf"):
        return 0

    return 5 / (minimum_span + 1)


def get_proximity_score(query_words, frequencies):
    if len(query_words) < 2:
        return 0

    title_positions = {}
    content_positions = {}

    for word in query_words:

        word_data = frequencies.get(word, {})

        title_positions[word] = word_data.get(
            "title_positions", []
        )

        content_positions[word] = word_data.get(
            "content_positions", []
        )

    title_score = calculate_proximity(title_positions)
    content_score = calculate_proximity(content_positions)

    return (title_score * 2) + content_score


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/search")
def search(q: str = Query(..., min_length=1), original: bool = False):

    original_query = q
    documents = load_documents()
    metadata = load_sqlite_metadata()

    corrected_query = (
        q if original else correct_spelling(q, load_sqlite_vocabulary())
    )
    q = corrected_query

    total_documents = int(metadata.get("total_documents", 0))
    average_document_length = float(metadata.get("average_document_length", 0))

    stop_words = {
        "is", "the", "a", "an", "of", "in",
        "on", "at", "to", "for", "and", "or",
        "what", "which", "who", "how", "why",
        "when", "where", "with", "by", "from"
    }

    all_words = re.findall(r"\b[a-z0-9]+\b", q.lower())

    query_words = list(dict.fromkeys(
        word for word in all_words if word not in stop_words
    ))

    if not query_words:
        query_words = list(dict.fromkeys(all_words))

    exact_phrase = " ".join(all_words)

    inverted_index = get_sqlite_postings(query_words)

    scores = {}
    matched_words = {}

    for word in query_words:

        matching_documents = inverted_index.get(word, {})
        document_frequency = len(matching_documents)

        if document_frequency == 0 or total_documents == 0:
            continue

        idf = math.log(
            1 + (
                total_documents - document_frequency + 0.5
            ) / (
                document_frequency + 0.5
            )
        )

        for doc_id, frequencies in matching_documents.items():

            doc_id = int(doc_id)

            if doc_id >= len(documents):
                continue

            title_tf = frequencies.get("title", 0)
            content_tf = frequencies.get("content", 0)

            tf = content_tf + (title_tf * TITLE_WEIGHT)

            title_relevance_bonus = min(title_tf * 8, 24)

            doc_length = frequencies.get("document_length", 0)

            if average_document_length > 0:
                length_factor = (
                    1 - B
                    + B * doc_length / average_document_length
                )
            else:
                length_factor = 1

            denominator = tf + K1 * length_factor

            if denominator == 0:
                continue

            score = (
                idf
                * (tf * (K1 + 1))
                / denominator
            )

            score += title_relevance_bonus

            scores[doc_id] = scores.get(doc_id, 0) + score

            if doc_id not in matched_words:
                matched_words[doc_id] = set()

            matched_words[doc_id].add(word)

    results = []

    for doc_id, score in scores.items():

        doc = documents[doc_id]

        words_matched = len(matched_words[doc_id])
        total_words = len(query_words)

        # Reduce score of weak matches instead of removing them
        if total_words > 1 and words_matched < 2:
            score *= 0.35

        coverage_ratio = words_matched / total_words

        score += coverage_ratio * 25

        if total_words > 1 and words_matched == total_words:
            score += 25

        title_text = normalize_text(doc.get("title", ""))

        if exact_phrase and exact_phrase in title_text:
            score += 40

        title_matched_words = sum(
            1 for word in query_words
            if word in title_text.split()
        )

        if title_matched_words == len(query_words):
            score += 30
        elif title_matched_words > 0:
            score += title_matched_words * 10

        content_text = normalize_text(doc.get("content", ""))

        phrase_match = False

        if len(all_words) > 1:
            if exact_phrase in title_text:
                score += 4
                phrase_match = True

            elif exact_phrase in content_text:
                score += 2
                phrase_match = True

        document_frequencies = {}

        for word in query_words:
            document_frequencies[word] = (
                inverted_index.get(word, {}).get(str(doc_id), {})
            )

        proximity_score = get_proximity_score(
            query_words,
            document_frequencies
        )

        score += proximity_score

        results.append({
            "title": doc.get("title", ""),
            "url": doc.get("url", ""),
            "score": round(score, 4),
	    "content": generate_smart_snippet(
  	     doc.get("content", ""),
  	     query_words
             ),
            "highlighted_content": highlight_query_words(
             generate_smart_snippet(
             doc.get("content", ""),
             query_words
             ),
             query_words
             ),
            "matched_words": words_matched,
            "phrase_match": phrase_match,
            "proximity_score": round(proximity_score, 4)
        })

    # Remove duplicate local URLs while preserving result order
    unique_local_results = []
    existing_urls = set()

    for item in results:
        normalized_url = normalize_url(item.get("url", ""))

        if normalized_url and normalized_url in existing_urls:
            continue

        if normalized_url:
            existing_urls.add(normalized_url)

        unique_local_results.append(item)

    results = unique_local_results

    # Add external results only when their URLs are not already present
    external_results = search_external_web(corrected_query)

    for item in external_results:
        normalized_url = normalize_url(item.get("url", ""))

        if not normalized_url or normalized_url in existing_urls:
            continue

        existing_urls.add(normalized_url)

        # Keep external web descriptions short and readable
        short_content = re.sub(
            r"\s+", " ", item.get("content", "")
        ).strip()

        if len(short_content) > 180:
            short_content = short_content[:177].rsplit(" ", 1)[0] + "..."

        item["content"] = short_content

        item["highlighted_content"] = highlight_query_words(
            short_content,
            query_words
        )
        item["matched_words"] = 0
        item["phrase_match"] = False
        item["proximity_score"] = 0
        results.append(item)

    # Improved query-intent relevance ranking
    query_terms = set(query_words)

    local_results = [
        item for item in results
        if item.get("source") != "web"
    ]

    max_local_score = max(
        (item.get("score", 0) for item in local_results),
        default=1
    ) or 1

    for item in results:
        normalized_title = normalize_text(item.get("title", ""))
        normalized_content = normalize_text(item.get("content", ""))

        title_terms = set(normalized_title.split())
        content_terms = set(normalized_content.split())

        total_terms = max(len(query_terms), 1)
        title_ratio = len(query_terms & title_terms) / total_terms
        content_ratio = len(query_terms & content_terms) / total_terms

        exact_title = " ".join(query_words) in normalized_title
        exact_content = " ".join(query_words) in normalized_content

        text_relevance = (
            title_ratio * 75
            + content_ratio * 15
            + (10 if exact_title else 0)
            + (2 if exact_content else 0)
        )

        # Penalize generic pages even when organization names
        # accidentally contain the searched keyword
        title_text = normalize_text(item.get("title", ""))

        generic_title_phrases = (
            "organizational chart",
            "organization chart",
            "overview",
            "about ",
            "contact ",
            "directory",
            "employment",
            "careers"
        )

        if any(
            title_text.startswith(phrase)
            for phrase in generic_title_phrases
        ):
            text_relevance -= 25

        if item.get("source") == "web":
            source_score = min(max(item.get("score", 0), 0), 1) * 100
            item["relevance_score"] = round(
                source_score * 0.7 + text_relevance * 0.3, 4
            )
        else:
            normalized_bm25 = (
                item.get("score", 0) / max_local_score
            ) * 100

            item["relevance_score"] = round(
                normalized_bm25 * 0.7 + text_relevance * 0.3, 4
            )

    results.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    # Domain diversity: maximum 2 results per domain in top 10
    top_results = []
    domain_counts = {}
    selected_indices = set()

    for index, item in enumerate(results):
        if len(top_results) >= 10:
            break

        url = item.get("url", "").lower()
        domain = url.split("://")[-1].split("/")[0]
        domain = domain.removeprefix("www.")

        if not domain:
            domain = f"unknown-{index}"

        if domain_counts.get(domain, 0) < 2:
            top_results.append(item)
            domain_counts[domain] = domain_counts.get(domain, 0) + 1
            selected_indices.add(index)

    results = top_results + [
        item for index, item in enumerate(results)
        if index not in selected_indices
    ]

    return {
        "query": original_query,
        "corrected_query": corrected_query,
        "total_results": len(results),
        "results": results
    }





@app.get("/images")
def search_images(q: str = Query(..., min_length=1)):

    if not tavily_client:
        return {"query": q, "total_results": 0, "results": []}

    try:
        response = cached_tavily_search(
            q,
            search_depth="basic",
            max_results=20,
            include_images=True,
            include_image_descriptions=True
        )

        results = []
        seen_urls = set()
        image_items = []

        # General query-related images
        for item in response.get("images", []):
            image_items.append((item, q))

        # Images extracted from individual search result pages
        for page in response.get("results", []):
            page_title = page.get("title") or q

            for item in page.get("images", []):
                image_items.append((item, page_title))

        for item, fallback_caption in image_items:
            if isinstance(item, str):
                image_url = item.strip()
                description = fallback_caption

            elif isinstance(item, dict):
                image_url = str(item.get("url") or "").strip()
                description = str(
                    item.get("description") or fallback_caption
                ).strip()

            else:
                continue

            if not image_url:
                continue

            try:
                parsed = urlsplit(image_url)
                if parsed.scheme not in ("http", "https"):
                    continue
            except ValueError:
                continue

            if image_url in seen_urls:
                continue

            seen_urls.add(image_url)

            results.append({
                "image_url": image_url,
                "description": description or q
            })

        return {
            "query": q,
            "total_results": len(results),
            "results": results
        }

    except Exception as error:
        print(f"Image search error: {error}")
        return {
            "query": q,
            "total_results": 0,
            "results": [],
            "error": "Image search is temporarily unavailable."
        }



@app.get("/videos")
def search_videos(q: str = Query(..., min_length=1)):
    if not tavily_client:
        return {"query": q, "total_results": 0, "results": []}

    try:
        from urllib.parse import parse_qs

        domains = [
            "youtube.com", "youtu.be",
            "vimeo.com", "dailymotion.com"
        ]

        # Single search for faster responses and lower API usage.
        responses = [
            cached_tavily_search(
                f"{q} videos",
                search_depth="basic",
                max_results=20,
                include_domains=domains
            )
        ]

        results = []
        seen = set()

        for response in responses:
            for item in response.get("results", []):
                url = (item.get("url") or "").strip()
                title = (item.get("title") or "").strip()
                content = (item.get("content") or "").strip()

                if not url:
                    continue

                if not title and "meesho.com" not in url.lower():
                    continue

                try:
                    parsed = urlsplit(url)
                    host = (parsed.hostname or "").lower()
                    path = parsed.path
                except ValueError:
                    continue

                video_id = None
                platform = None

                if host == "youtu.be" or host.endswith(".youtu.be"):
                    video_id = path.strip("/").split("/")[0]
                    platform = "YouTube"

                elif host == "youtube.com" or host.endswith(".youtube.com"):
                    video_id = (
                        parse_qs(parsed.query).get("v", [None])[0]
                        or next(
                            (path[len(prefix):].split("/")[0]
                             for prefix in ("/shorts/", "/embed/", "/live/")
                             if path.startswith(prefix)),
                            None
                        )
                    )
                    platform = "YouTube"

                elif host == "vimeo.com" or host.endswith(".vimeo.com"):
                    parts = [part for part in path.split("/") if part]
                    if parts and parts[-1].isdigit():
                        video_id = parts[-1]
                        platform = "Vimeo"

                elif host == "dailymotion.com" or host.endswith(".dailymotion.com"):
                    parts = [part for part in path.split("/") if part]
                    if len(parts) >= 2 and parts[0] == "video":
                        video_id = parts[1].split("_")[0]
                        platform = "Dailymotion"

                if not video_id or not platform:
                    continue

                if platform == "YouTube" and not re.fullmatch(
                    r"[A-Za-z0-9_-]{11}", video_id
                ):
                    continue

                if platform == "Dailymotion" and not re.fullmatch(
                    r"[A-Za-z0-9]+", video_id
                ):
                    continue

                unique_key = (platform, video_id)
                if unique_key in seen:
                    continue

                seen.add(unique_key)

                results.append({
                    "title": title,
                    "url": url,
                    "content": content[:220],
                    "platform": platform,
                    "thumbnail_url": (
                        f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
                        if platform == "YouTube" else None
                    )
                })

                if len(results) >= 30:
                    break

            if len(results) >= 30:
                break

        return {
            "query": q,
            "total_results": len(results),
            "results": results
        }

    except Exception as error:
        print(f"Video search error: {error}")
        return {
            "query": q,
            "total_results": 0,
            "results": [],
            "error": "Video search is temporarily unavailable."
        }



@app.get("/news")
def search_news(q: str = Query(..., min_length=1)):

    if not tavily_client:
        return {"query": q, "total_results": 0, "results": []}

    try:
        from datetime import datetime, timezone, timedelta
        from email.utils import parsedate_to_datetime
        from urllib.parse import urlsplit
        import math

        query_lower = q.lower().strip()

        stop_words = {
            "news", "latest", "breaking", "press", "release",
            "the", "and", "for", "with", "from", "about",
            "what", "when", "where", "who", "why", "how",
            "today", "recent", "update", "updates"
        }

        query_terms = {
            word for word in re.findall(r"\b[a-z0-9]+\b", query_lower)
            if word not in stop_words and len(word) > 1
        }

        news_query = (
            q if any(x in query_lower for x in
                     ("news", "latest", "breaking", "press release"))
            else f"{q} latest news"
        )

        # Single news search for faster responses and lower API usage.
        responses = [
            cached_tavily_search(
                news_query,
                topic="news",
                search_depth="basic",
                max_results=20
            )
        ]

        today = datetime.now(timezone.utc).date()
        cutoff_date = today - timedelta(days=180)

        blocked_domains = {
            "youtube.com", "youtu.be", "facebook.com",
            "instagram.com", "linkedin.com", "twitter.com",
            "x.com", "tavily.com"
        }

        blocked_titles = (
            "company profile", "organizational chart",
            "organization chart", "contact us", "about us",
            "privacy policy", "privacy notice", "sitemap",
            "podcast", "newsletter", "events calendar",
            "careers", "jobs at", "directory",
            "frequently asked questions", "terms of use"
        )

        blocked_paths = {
            "podcast", "podcasts", "archive", "archives",
            "sitemap", "privacy", "careers", "directory",
            "newsletter", "newsletters"
        }

        results_by_url = {}

        for response in responses:
            for item in response.get("results", []):
                url = (item.get("url") or "").strip()
                title = re.sub(
                    r"\s+", " ", (item.get("title") or "")
                ).strip()
                content = re.sub(
                    r"\s+", " ", (item.get("content") or "")
                ).strip()

                if not url or not title:
                    continue

                try:
                    parsed_url = urlsplit(url)
                    domain = (parsed_url.hostname or "").lower()
                    domain = domain.removeprefix("www.")
                except ValueError:
                    continue

                if not domain or domain in blocked_domains:
                    continue

                if any(domain.endswith("." + d) for d in blocked_domains):
                    continue

                if any(x in title.lower() for x in blocked_titles):
                    continue

                path_parts = [
                    part.lower() for part in parsed_url.path.split("/") if part
                ]

                if any(part in blocked_paths for part in path_parts):
                    continue

                title_lower = title.lower()
                content_lower = content.lower()
                searchable = title_lower + " " + content_lower

                # Score relevance instead of accepting any single word match.
                matched_terms = {
                    term for term in query_terms if term in searchable
                }
                title_matches = {
                    term for term in query_terms if term in title_lower
                }

                if query_terms:
                    required_matches = max(
                        1, math.ceil(len(query_terms) * 0.6)
                    )

                    if len(matched_terms) < required_matches:
                        continue

                    if not title_matches:
                        continue

                relevance_score = (
                    len(title_matches) * 3
                    + len(matched_terms)
                    + (4 if query_lower in title_lower else 0)
                )

                published = item.get("published_date")
                published_date = None

                if published:
                    try:
                        parsed_date = datetime.fromisoformat(
                            str(published).replace("Z", "+00:00")
                        )
                        if parsed_date.tzinfo is None:
                            parsed_date = parsed_date.replace(
                                tzinfo=timezone.utc
                            )
                        published_date = parsed_date.date()
                    except (ValueError, TypeError, OverflowError):
                        try:
                            published_date = parsedate_to_datetime(
                                str(published)
                            ).date()
                        except (ValueError, TypeError, OverflowError):
                            published_date = None

                if published_date and (
                    published_date < cutoff_date
                    or published_date > today
                ):
                    continue

                normalized_url = normalize_url(url)
                if not normalized_url:
                    continue

                result = {
                    "title": title,
                    "url": url,
                    "content": content[:220] + (
                        "..." if len(content) > 220 else ""
                    ),
                    "published_date": (
                        published_date.isoformat()
                        if published_date else None
                    ),
                    "source_name": domain,
                    "source": "news",
                    "_score": relevance_score
                }

                previous = results_by_url.get(normalized_url)

                if (
                    previous is None
                    or relevance_score > previous["_score"]
                ):
                    results_by_url[normalized_url] = result

        # Remove near-identical headlines from different news websites.
        unique_results = []
        seen_title_tokens = []

        for item in sorted(
            results_by_url.values(),
            key=lambda x: (
                x["_score"],
                x["published_date"] or ""
            ),
            reverse=True
        ):
            title_tokens = set(
                re.findall(r"\b[a-z0-9]+\b", item["title"].lower())
            )

            duplicate = False

            for previous_tokens in seen_title_tokens:
                if not title_tokens or not previous_tokens:
                    continue

                similarity = len(
                    title_tokens & previous_tokens
                ) / len(title_tokens | previous_tokens)

                if similarity >= 0.78:
                    duplicate = True
                    break

            if duplicate:
                continue

            seen_title_tokens.append(title_tokens)
            item.pop("_score", None)
            unique_results.append(item)

            if len(unique_results) >= 40:
                break

        unique_results.sort(
            key=lambda item: item["published_date"] or "",
            reverse=True
        )

        return {
            "query": q,
            "total_results": len(unique_results),
            "results": unique_results
        }

    except Exception as error:
        print(f"News search error: {error}")
        return {
            "query": q,
            "total_results": 0,
            "results": [],
            "error": "News search is temporarily unavailable."
        }


@app.get("/shopping")
def search_shopping(q: str = Query(..., min_length=1)):
    if not tavily_client:
        return {"query": q, "total_results": 0, "results": []}

    try:
        import html
        import json
        from html.parser import HTMLParser
        from urllib.request import Request, urlopen
        from urllib.parse import urljoin

        # Search Flipkart using multiple variations for more product coverage.
        responses = []

        from concurrent.futures import ThreadPoolExecutor, as_completed

        search_queries = [
            f"{q} individual product model buy online India",
            f"best selling {q} products models India Flipkart",
            f"popular latest {q} models specifications India"
        ]

        def search_flipkart(query):
            try:
                return cached_tavily_search(
                    query,
                    search_depth="basic",
                    max_results=20,
                    include_domains=["flipkart.com"],
                    include_images=True
                )
            except Exception as error:
                print(f"SHOPPING DEBUG: Flipkart search failed: {error}")
                return {"results": []}

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(search_flipkart, query)
                for query in search_queries
            ]

            for future in as_completed(futures):
                try:
                    responses.append(future.result())
                except Exception as error:
                    print("SHOPPING DEBUG: Search failed:", error)


        generic_words = (
            "online shopping", "shop online", "buy laptops online",
            "laptops online", "budget laptops", "all products",
            "product categories", "best prices in india",
            "home page", "great indian festival", "business deals",
            "electronics store", "shop by category", "refurbished laptops",
            "buy products online", "all categories"
        )

        blocked_paths = (
            "/search", "/search?", "/category", "/categories",
            "/collections", "/store", "/offers", "/deals",
            "/sale", "/brand", "/brands"
        )

        def is_product_url(url, host, path):
            lower_path = path.lower()

            if any(x in lower_path for x in blocked_paths):
                return False

            if host.endswith("amazon.in"):
                return "/dp/" in lower_path or "/gp/product/" in lower_path

            if host.endswith("flipkart.com"):
                return "/p/" in lower_path

            if host.endswith("myntra.com"):
                return "/buy" in lower_path

            if host.endswith("croma.com"):
                return "/p/" in lower_path or "/product/" in lower_path

            if host.endswith("reliancedigital.com"):
                return "/p/" in lower_path or "/product/" in lower_path

            if host.endswith("tatacliq.com"):
                return "/p-mp" in lower_path or "/product/" in lower_path

            if host.endswith("ajio.com"):
                return "/p/" in lower_path or "/product/" in lower_path

            if host.endswith("meesho.com"):
                return "/p/" in lower_path

            return False

        def clean_product_title(title, url, host, path):
            generic = any(word in title.lower() for word in generic_words)

            if host.endswith("meesho.com") and (
                not title or generic or title.lower().startswith("http")
            ):
                slug = path.split("/p/")[0].rstrip("/").split("/")[-1]

                if not slug:
                    return ""

                title = slug.replace("-", " ").replace("_", " ")
                title = " ".join(title.split()).title()

            elif host.endswith("flipkart.com") and generic:
                slug = path.split("/p/")[0].rstrip("/").split("/")[-1]

                if not slug or slug.lower() == "product":
                    return ""

                title = slug.replace("-", " ").replace("_", " ")
                title = " ".join(title.split()).title()

                replacements = {
                    "Intel Core I3": "Intel Core i3",
                    "Intel Core I5": "Intel Core i5",
                    "Intel Core I7": "Intel Core i7",
                    "Intel Core I9": "Intel Core i9",
                    "Amd": "AMD",
                    "Hp ": "HP ",
                    "Asus ": "ASUS ",
                    "Lenovo ": "Lenovo ",
                    "Dell ": "DELL ",
                    "Ssd": "SSD",
                    "Hdd": "HDD",
                    "Gb": "GB",
                    "Tb": "TB",
                    "Rtx": "RTX",
                    "Gtx": "GTX",
                    "Oled": "OLED",
                    "Windows": "Windows"
                }

                for old, new in replacements.items():
                    title = title.replace(old, new)

            elif generic:
                return ""

            title = re.sub(
                r"\s+Rs\.?\s*[0-9,]+.*$",
                "",
                title,
                flags=re.IGNORECASE
            )
            title = re.sub(
                r"\s+-\s+Buy\b.*$",
                "",
                title,
                flags=re.IGNORECASE
            )

            return title.strip()

        class MetaParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.meta = {}
                self.jsonld = []
                self.in_jsonld = False
                self.script_data = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)

                if tag.lower() == "meta":
                    key = (
                        attrs.get("property")
                        or attrs.get("name")
                        or attrs.get("itemprop")
                    )
                    value = attrs.get("content")
                    if key and value:
                        self.meta[key.lower()] = value.strip()

                if tag.lower() == "script" and (
                    "ld+json" in attrs.get("type", "").lower()
                ):
                    self.in_jsonld = True
                    self.script_data = []

            def handle_data(self, data):
                if self.in_jsonld:
                    self.script_data.append(data)

            def handle_endtag(self, tag):
                if tag.lower() == "script" and self.in_jsonld:
                    self.jsonld.append("".join(self.script_data))
                    self.in_jsonld = False
                    self.script_data = []

        def find_product_data(data):
            if isinstance(data, list):
                for item in data:
                    found = find_product_data(item)
                    if found:
                        return found

            if isinstance(data, dict):
                types = data.get("@type", [])
                if isinstance(types, str):
                    types = [types]

                if any(str(t).lower() == "product" for t in types):
                    return data

                graph = data.get("@graph", [])
                found = find_product_data(graph)
                if found:
                    return found

                for value in data.values():
                    if isinstance(value, (dict, list)):
                        found = find_product_data(value)
                        if found:
                            return found

            return None

        results = []
        seen = set()
        print("SHOPPING DEBUG: Tavily results =", sum(len(r.get("results", [])) for r in responses))

        for response in responses:
            for item in response.get("results", []):
                url = (item.get("url") or "").strip()
                title = html.unescape((item.get("title") or "").strip())
                content = html.unescape((item.get("content") or "").strip())

                if not url or not title:
                    continue

                try:
                    parsed = urlsplit(url)
                    host = (parsed.hostname or "").lower()
                    path = parsed.path or ""
                    if parsed.scheme not in ("http", "https"):
                        continue
                except ValueError:
                    continue

                if not is_product_url(url, host, path):
                    continue

                # Extract price from the original title before cleaning it.
                price_match = re.search(
                    r"\bRs\.?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
                    title,
                    flags=re.IGNORECASE
                )
                extracted_price = (
                    price_match.group(1).replace(",", "")
                    if price_match else ""
                )

                title = clean_product_title(title, url, host, path)

                if not title:
                    continue

                # Reject products unrelated to the user's shopping query.
                query_terms = set(normalize_text(q).split())
                title_terms = set(normalize_text(title).split())

                category_groups = {
                    "laptop": {"laptop", "notebook", "macbook", "chromebook"},
                    "phone": {"phone", "smartphone", "iphone", "mobile"},
                    "watch": {"watch", "smartwatch"},
                    "headphone": {"headphone", "headphones", "earbuds", "earphone"},
                    "tablet": {"tablet", "ipad"},
                    "shoes": {"shoe", "shoes", "sneaker", "sneakers"},
                    "shirt": {"shirt", "shirts", "tshirt", "t-shirt"},
                    "backpack": {"backpack", "rucksack", "bag", "bags"}
                }

                query_categories = [
                    words for words in category_groups.values()
                    if query_terms.intersection(words)
                ]

                if query_categories:
                    if not any(title_terms.intersection(words) for words in query_categories):
                        continue

                    category_name = next(
                        (
                            name for name, words in category_groups.items()
                            if query_terms.intersection(words)
                        ),
                        None
                    )

                    accessory_terms = {
                        "laptop": {
                            "backpack", "rucksack", "sleeve", "briefcase",
                            "charger", "adapter", "mouse", "keyboard",
                            "cooling", "stand", "skin", "skins",
                            "cover", "covers", "bag", "bags",
                            "accessories", "case", "cases",
                            "sleeves", "pouch", "pouches"
                        },
                        "phone": {
                            "case", "cover", "charger", "cable",
                            "screen", "protector", "holder"
                        },
                        "watch": {"strap", "band", "protector", "cover"},
                        "tablet": {"case", "cover", "stand", "protector"}
                    }

                    if (
                        category_name in accessory_terms
                        and title_terms.intersection(accessory_terms[category_name])
                    ):
                        continue
                elif query_terms and not query_terms.intersection(title_terms):
                    continue
                    continue

                # Flipkart product IDs remain the same across duplicate URLs.
                if host.endswith("flipkart.com"):
                    product_id = path.split("/p/")[-1].strip("/").split("/")[0]
                    key = f"flipkart:{product_id}" if product_id else normalize_url(url)
                else:
                    key = normalize_url(url)

                if key in seen:
                    continue
                seen.add(key)

                results.append({
                    "title": title,
                    "url": url,
                    "content": content[:220],
                    "source": host.removeprefix("www."),
                    "image_url": "",
                    "price": extracted_price
                })

                if len(results) >= 30:
                    break

            if len(results) >= 30:
                break

        print("SHOPPING DEBUG: After URL filtering =", len(results))

        # Fetch product pages concurrently for faster image and price extraction.
        from concurrent.futures import ThreadPoolExecutor

        def extract_product_details(product):
            try:
                request = Request(
                    product["url"],
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml"
                    }
                )

                with urlopen(request, timeout=3) as page:
                    page_html = page.read(500000).decode(
                        "utf-8", errors="ignore"
                    )

                parser = MetaParser()
                parser.feed(page_html)
                meta = parser.meta

                image = (
                    meta.get("og:image")
                    or meta.get("twitter:image")
                    or meta.get("twitter:image:src")
                )

                price = (
                    meta.get("product:price:amount")
                    or meta.get("og:price:amount")
                    or meta.get("price")
                )

                for raw_json in parser.jsonld:
                    try:
                        data = json.loads(raw_json)
                        product_data = find_product_data(data)

                        if not product_data:
                            continue

                        json_image = product_data.get("image")
                        if isinstance(json_image, list):
                            json_image = json_image[0] if json_image else ""

                        if isinstance(json_image, dict):
                            json_image = json_image.get("url", "")

                        image = image or json_image

                        offers = product_data.get("offers", {})
                        if isinstance(offers, list):
                            offers = offers[0] if offers else {}

                        if isinstance(offers, dict):
                            price = price or offers.get("price")

                        break
                    except (ValueError, TypeError, KeyError):
                        continue

                if image:
                    image = urljoin(product["url"], html.unescape(str(image)))
                    if image.startswith(("https://", "http://")):
                        product["image_url"] = image

                if price:
                    price = str(price).replace(",", "").strip()
                    if re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?', price):
                        product["price"] = price

            except Exception as error:
                print(
                    "SHOPPING IMAGE FETCH ERROR:",
                    product.get("url", ""),
                    repr(error),
                    flush=True
                )

            return product

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(extract_product_details, results))

        # Fetch Amazon images using each exact product title.
        for product in results:
            if product.get("image_url") or "amazon.in" not in product.get("source", ""):
                continue

            try:
                image_data = cached_tavily_search(
                    product["title"],
                    search_depth="basic",
                    max_results=3,
                    include_domains=["amazon.in"],
                    include_images=True
                )

                for image_url in image_data.get("images", []):
                    if (
                        isinstance(image_url, str)
                        and image_url.startswith("https://")
                        and "media-amazon.com" in image_url
                    ):
                        product["image_url"] = image_url
                        break

            except Exception as error:
                print("SHOPPING DEBUG: Amazon image lookup failed:", error)

        print("SHOPPING DEBUG: Images extracted =", sum(bool(p["image_url"]) for p in results))
        print("SHOPPING DEBUG: Products before image filtering =", len(results))

        # Hide products without an available product image.
        # Keep products even when Render cannot extract their images.

        return {
            "query": q,
            "total_results": len(results),
            "results": results
        }

    except Exception as error:
        print(f"Shopping search error: {error}")
        return {
            "query": q,
            "total_results": 0,
            "results": [],
            "error": "Shopping search is temporarily unavailable."
        }


@app.get("/suggest")
def suggest(q: str = Query(..., min_length=1)):
    query_parts = normalize_text(q).split()
    if not query_parts:
        return {"query": q, "suggestions": []}

    prefix = query_parts[-1]

    with sqlite3.connect(SQLITE_INDEX_FILE) as connection:
        exact_match = connection.execute(
            "SELECT 1 FROM terms WHERE word = ? LIMIT 1",
            (prefix,)
        ).fetchone()

        if exact_match:
            return {"query": q, "suggestions": []}

        matches = connection.execute(
            """SELECT word FROM terms
               WHERE substr(word, 1, ?) = ? AND word != ?
               ORDER BY document_frequency DESC, word ASC LIMIT 8""",
            (len(prefix), prefix, prefix)
        ).fetchall()

    return {"query": q, "suggestions": [row[0] for row in matches]}
