<div align="center">

# SearchX

### Discover More. Search Smarter.

**An Independently Built Hybrid Search Engine**

A custom search experience combining locally indexed web content,
relevance-based retrieval, and live web search.

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)
![Search](https://img.shields.io/badge/Hybrid_Search-6554C0?style=for-the-badge)

**5,000 Indexed Documents · BM25 Ranking · Live Web Search**

</div>

---

## Table of Contents

- Overview
- Project Highlights
- Features
- System Architecture
- Search Workflow
- Technology Stack
- API Reference
- Project Structure
- Getting Started
- Data and Indexing
- Current Scope
- Future Enhancements
- Developer

---

## Overview

SearchX is an independently developed hybrid search engine designed to explore the engineering concepts behind modern search systems.

It combines a custom-built web crawler, document collection, inverted indexing, BM25-based retrieval, relevance scoring, and external web search in a unified search application.

SearchX maintains its own searchable document collection while integrating live web search to extend information coverage.

The project demonstrates practical implementation of information retrieval, search ranking, web crawling, backend API development, and frontend engineering.

**Project Goal:** To independently design and develop a search engine combining custom indexing with external web retrieval.

## Project Highlights

| Capability | Implementation |
|---|---|
| Indexed Collection | 5,000 documents |
| Retrieval System | Custom inverted index |
| Ranking Algorithm | BM25 |
| Relevance Signals | Title relevance and query matching |
| External Search | Tavily API |
| Web Crawler | Custom Python crawler |
| Backend | FastAPI |
| Frontend | HTML, CSS and JavaScript |

---

## Features

### Core Search

- Hybrid search combining local and external web results.
- Custom inverted index for document retrieval.
- BM25-based local relevance ranking.
- Additional relevance signals for result ordering.
- Query processing and spelling correction.
- Duplicate URL handling.
- Domain diversity in displayed results.
- Search autocomplete and suggestions.

### Specialized Search

| Category | Functionality |
|---|---|
| All | Combined local and external web search |
| Images | Image search with gallery and preview |
| Videos | Video-focused search |
| News | News-focused search |
| Shopping | Product discovery and available product information |
| Forums | Community Discussions — coming soon |

### User Interface

- Custom SearchX visual identity.
- Clean and minimal search homepage.
- Responsive desktop and mobile layout.
- Interactive search suggestions.
- Category-based navigation.
- Image gallery and preview experience.

---

## System Architecture

SearchX follows a modular architecture connecting web crawling, document processing, indexing, query retrieval, ranking, and result presentation.

```mermaid
flowchart TD
    A["External Web Sources"] --> B["Custom Web Crawler"]
    B --> C["Content Extraction"]
    C --> D["Document Collection"]
    D --> E["Index Builder"]
    E --> F["Custom Inverted Index"]

    G["User"] --> H["SearchX Frontend"]
    H --> I["FastAPI Backend"]
    I --> J["Query Processing"]

    J --> K["Local Search"]
    F --> K
    K --> L["BM25 Retrieval"]
    L --> M["Relevance Ranking"]

    J --> N["Tavily Web Search"]
    N --> O["External Results"]

    M --> P["Result Integration"]
    O --> P
    P --> Q["Search Results"]
    Q --> H
```

### Architecture Components

**1. Web Crawling Layer**

The custom crawler visits configured seed websites, extracts page information, and collects documents for the local search corpus.

**2. Document Processing Layer**

Collected pages are represented as structured documents containing their URL, title, and content.

**3. Indexing Layer**

The index builder processes document text and creates an inverted index containing term frequencies and document statistics.

**4. Query Processing Layer**

The backend receives search queries, processes query terms, and applies spelling correction where appropriate.

**5. Retrieval and Ranking Layer**

The local retrieval system uses the inverted index and BM25-based scoring. Additional relevance signals help determine result ordering.

**6. External Search Layer**

Tavily provides external web search results to complement the local document collection.

**7. Presentation Layer**

The frontend displays the combined results through the SearchX interface and specialized search categories.

---

## Search Workflow

### 1. Query Submission

A user enters a search query through the SearchX interface.

### 2. Query Processing

The FastAPI backend receives and processes the query.

### 3. Inverted Index Lookup

Processed query terms are matched against the custom inverted index to identify relevant local documents.

### 4. BM25 Retrieval

SearchX uses BM25 to calculate local document relevance.

**Implementation parameters:**

- K1 = 1.5
- B = 0.75
- Title weight = 2

BM25 considers term frequency, inverse document frequency, and document length.

### 5. Additional Relevance Scoring

Additional relevance signals include title relevance and query matching.

### 6. External Web Retrieval

Tavily retrieves external web information to complement local search results.

### 7. Result Integration

Local and external results are integrated with duplicate handling and domain diversity considerations.

### 8. Result Presentation

The final search response is displayed through the SearchX frontend.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Frontend | HTML5, CSS3, JavaScript |
| Search Ranking | BM25 |
| Information Retrieval | Custom Inverted Index |
| Web Crawling | Requests, BeautifulSoup |
| External Search | Tavily API |
| Environment Configuration | python-dotenv |
| ASGI Server | Uvicorn |

---

## API Reference

SearchX provides HTTP GET endpoints for its core search functionality.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serves the SearchX homepage |
| GET | `/search?q=` | Hybrid search |
| GET | `/images?q=` | Image search |
| GET | `/videos?q=` | Video search |
| GET | `/news?q=` | News search |
| GET | `/shopping?q=` | Shopping search |
| GET | `/suggest?q=` | Search autocomplete |

### Example Requests

```http
GET /search?q=Python
GET /images?q=space exploration
GET /videos?q=machine learning
GET /news?q=artificial intelligence
GET /shopping?q=wireless headphones
GET /suggest?q=prog
```

The `/search` endpoint also supports the optional `original=true` parameter to retain the original query instead of applying spelling correction.

---

## Project Structure

```text
SearchX/
│
├── main.py
│   └── FastAPI application, search logic and API endpoints
│
├── crawler.py
│   └── Custom web crawling and document collection
│
├── build_index.py
│   └── Inverted index generation
│
├── requirements.txt
│   └── Python dependencies
│
├── README.md
│   └── Project documentation
│
├── data/
│   ├── index.json
│   │   └── Crawled document collection
│   │
│   └── inverted_index.json
│       └── Generated search index
│
├── static/
│   └── index.html
│       └── SearchX frontend
│
└── .env
    └── Private API configuration (not committed)
```

---

## Getting Started

### Prerequisites

- Python 3.10 or later
- pip package manager
- Git
- Tavily API key for external search functionality

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd SearchX
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

**Activate the environment.**

**Windows**

```bash
venv\Scripts\activate
```

**Linux / macOS**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
TAVILY_API_KEY=your_tavily_api_key
```

Keep API credentials private. Never commit the `.env` file to a public repository.

### 5. Start the Application

```bash
uvicorn main:app --reload
```

Open the application:

**http://127.0.0.1:8000**

---

## Data and Indexing

SearchX maintains two primary data artifacts:

| File | Purpose |
|---|---|
| `data/index.json` | Stores the crawled document collection |
| `data/inverted_index.json` | Stores the generated inverted index |

To rebuild the inverted index from the available document collection:

```bash
python build_index.py
```

The crawler and index builder are separate components. Rebuilding the index processes the existing document collection; it does not perform web crawling.

---

## Current Scope

The current implementation includes:

- Local document retrieval.
- External web search integration.
- BM25-based ranking.
- Custom document indexing.
- Image, video, news, and shopping search.
- Search autocomplete and spelling correction.
- Responsive search interface.

The Community Discussions section is currently a coming-soon interface rather than a functional discussion platform.

External search functionality depends on API availability and configured credentials.

---

## Future Enhancements

- Further improve relevance evaluation across diverse queries.
- Expand and diversify the indexed document collection.
- Improve indexing efficiency and storage optimization.
- Strengthen search quality and performance.
- Extend specialized search capabilities.
- Complete the Community Discussions experience.
- Deploy a publicly accessible version of SearchX.

---

## Developer

**Independently designed and developed as a personal technical project.**

This project represents practical implementation and exploration of:

- Search engine fundamentals.
- Information retrieval and ranking algorithms.
- Web crawling and document processing.
- Custom indexing systems.
- Backend API development.
- Frontend engineering.
- External search API integration.

---

<div align="center">

# SearchX

### Explore Information. Discover Connections. Search Smarter.

**Built independently with Python and a passion for search technology.**

</div>
