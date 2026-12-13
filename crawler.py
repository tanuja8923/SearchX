
import requests
import json
import time
from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "SearchXBot/1.0 (Educational Search Engine)"
}

MAX_PAGES = 5000
MAX_PAGES_PER_DOMAIN = 50
CRAWL_DELAY = 2

START_URLS = [
    # Programming, coding and web development
    "https://docs.python.org/3/",
    "https://developer.mozilla.org/en-US/docs/Web",
    "https://fastapi.tiangolo.com/",
    "https://docs.djangoproject.com/en/stable/",
    "https://nodejs.org/en/docs",
    "https://react.dev/learn",
    "https://www.w3schools.com/",
    "https://www.geeksforgeeks.org/",
    "https://stackoverflow.com/",
    "https://github.com/",
    "https://docs.oracle.com/en/java/",
    "https://isocpp.org/",
    "https://www.rust-lang.org/learn",
    "https://go.dev/doc/",
    "https://www.php.net/docs.php",
    "https://www.ruby-lang.org/en/documentation/",
    "https://kotlinlang.org/docs/home.html",
    "https://developer.android.com/",
    "https://docs.swift.org/",
    "https://www.typescriptlang.org/docs/",
    "https://www.gnu.org/software/bash/manual/",
    "https://git-scm.com/doc",

    # AI, machine learning and data science
    "https://huggingface.co/docs",
    "https://pytorch.org/docs/stable/",
    "https://www.tensorflow.org/learn",
    "https://scikit-learn.org/stable/",
    "https://numpy.org/doc/",
    "https://pandas.pydata.org/docs/",
    "https://jupyter.org/",
    "https://www.kaggle.com/",
    "https://openai.com/",
    "https://ai.google.dev/",
    "https://www.ibm.com/think",

    # Cybersecurity, networking and cloud
    "https://owasp.org/www-project-top-ten/",
    "https://www.cisa.gov/",
    "https://www.nist.gov/cyberframework",
    "https://attack.mitre.org/",
    "https://www.rfc-editor.org/",
    "https://www.cloudflare.com/learning/",
    "https://www.wireshark.org/docs/",
    "https://www.kali.org/docs/",
    "https://www.linux.org/",
    "https://ubuntu.com/tutorials",
    "https://docs.docker.com/",
    "https://kubernetes.io/docs/",
    "https://docs.aws.amazon.com/",
    "https://learn.microsoft.com/",
    "https://cloud.google.com/docs",

    # Databases and software tools
    "https://www.postgresql.org/docs/",
    "https://dev.mysql.com/doc/",
    "https://www.mongodb.com/docs/",
    "https://redis.io/docs/",
    "https://www.sqlite.org/docs.html",
    "https://www.elastic.co/guide/",
    "https://www.figma.com/resource-library/",

    # Science, space and environment
    "https://www.nasa.gov/",
    "https://science.nasa.gov/",
    "https://www.noaa.gov/",
    "https://www.energy.gov/",
    "https://www.science.gov/",
    "https://www.nature.com/",
    "https://www.scientificamerican.com/",
    "https://www.nationalgeographic.com/",
    "https://www.usgs.gov/",
    "https://www.epa.gov/",
    "https://www.britannica.com/science",
    "https://www.jpl.nasa.gov/",

    # Education, universities and research
    "https://www.khanacademy.org/",
    "https://www.open.edu/openlearn/",
    "https://www.edx.org/",
    "https://www.coursera.org/",
    "https://ocw.mit.edu/",
    "https://www.harvard.edu/",
    "https://www.stanford.edu/",
    "https://arxiv.org/",
    "https://www.ams.org/",
    "https://www.mathsisfun.com/",
    "https://mathworld.wolfram.com/",

    # General knowledge, history and culture
    "https://en.wikipedia.org/wiki/Main_Page",
    "https://www.britannica.com/",
    "https://www.history.com/",
    "https://www.gutenberg.org/",
    "https://www.loc.gov/",
    "https://www.si.edu/",
    "https://www.metmuseum.org/",
    "https://www.worldhistory.org/",
    "https://www.archives.gov/",
    "https://www.unesco.org/",

    # News and current affairs
    "https://www.bbc.com/",
    "https://www.reuters.com/",
    "https://apnews.com/",
    "https://www.theguardian.com/",
    "https://www.dw.com/",
    "https://indianexpress.com/",
    "https://www.thehindu.com/",
    "https://www.ndtv.com/",

    # Health, medicine and biology
    "https://www.who.int/",
    "https://www.cdc.gov/",
    "https://www.nhs.uk/",
    "https://medlineplus.gov/",
    "https://www.health.harvard.edu/",
    "https://www.mayoclinic.org/",
    "https://www.ncbi.nlm.nih.gov/",
    "https://www.fda.gov/",

    # Business, economics and finance
    "https://www.investopedia.com/",
    "https://www.worldbank.org/",
    "https://www.imf.org/",
    "https://www.oecd.org/",
    "https://www.sec.gov/",
    "https://www.rbi.org.in/",
    "https://www.nseindia.com/",
    "https://www.moneycontrol.com/",

    # Government, law and public information
    "https://www.india.gov.in/",
    "https://www.mygov.in/",
    "https://www.usa.gov/",
    "https://www.un.org/",
    "https://www.indiacode.nic.in/",
    "https://legislative.gov.in/",

    # Geography, travel and countries
    "https://www.worldatlas.com/",
    "https://www.cia.gov/the-world-factbook/",
    "https://www.lonelyplanet.com/",
    "https://www.wikivoyage.org/",
    "https://www.unwto.org/",

    # Food, agriculture and gardening
    "https://www.fao.org/",
    "https://www.usda.gov/",
    "https://icar.org.in/",
    "https://agriculture.gov.in/",
    "https://www.bbcgoodfood.com/",
    "https://www.allrecipes.com/",
    "https://www.rhs.org.uk/",

    # Animals, wildlife and nature
    "https://www.worldwildlife.org/",
    "https://www.iucn.org/",
    "https://www.audubon.org/",
    "https://www.nationalzoo.si.edu/",

    # Sports
    "https://olympics.com/",
    "https://www.espn.com/",
    "https://www.fifa.com/",
    "https://www.icc-cricket.com/",
    "https://www.wimbledon.com/",

    # Entertainment, books, music and arts
    "https://www.imdb.com/",
    "https://www.rottentomatoes.com/",
    "https://www.poetryfoundation.org/",
    "https://www.musictheory.net/",
    "https://www.artic.edu/",
    "https://www.goodreads.com/",

    # Mathematics and reference
    "https://www.iana.org/domains/reserved",
    "https://example.com"
]
session = requests.Session()
session.headers.update(HEADERS)

robots_cache = {}


def normalize_url(url):
    url, _ = urldefrag(url)
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        return None

    if not parsed.netloc:
        return None

    return url.rstrip("/")


def get_robots_parser(url):
    domain = urlparse(url).netloc
    robots_url = f"{urlparse(url).scheme}://{domain}/robots.txt"

    if domain not in robots_cache:
        parser = RobotFileParser()
        parser.set_url(robots_url)

        try:
            response = session.get(robots_url, timeout=10)

            if response.status_code == 200:
                parser.parse(response.text.splitlines())
            elif response.status_code in (401, 403):
                parser.parse(["User-agent: *", "Disallow: /"])
            else:
                parser.parse([])

            robots_cache[domain] = parser

        except requests.RequestException:
            print(f"Could not check robots.txt: {domain}")
            robots_cache[domain] = None

    return robots_cache[domain]


def crawl_website(url):
    try:
        response = session.get(
            url,
            timeout=15,
            allow_redirects=True
        )

        response.raise_for_status()

        if "text/html" not in response.headers.get("Content-Type", ""):
            return None, []

        final_url = normalize_url(response.url)

        if not final_url:
            return None, []

        response.encoding = response.apparent_encoding
        soup = BeautifulSoup(response.text, "html.parser")

        links = []

        for tag in soup.find_all("a", href=True):
            try:
                link = normalize_url(urljoin(final_url, tag["href"]))

                if link:
                    links.append(link)

            except (ValueError, TypeError):
                continue

        for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "button", "noscript", "svg"]):
            element.decompose()

        title = soup.title.get_text(strip=True) if soup.title else "No Title"

        if "rfc-editor.org/info/" in final_url:
            rfc_sections = soup.find_all("pre")
            content = " ".join(
                section.get_text(" ", strip=True)
                for section in rfc_sections
            )
        else:
            content = soup.get_text(" ", strip=True)

        page = {
            "url": final_url,
            "title": title,
            "content": content[:5000]
        }

        return page, links

    except requests.RequestException as error:
        print(f"Failed: {url} - {error}")
        return None, []


def run_crawler():
    queue = deque()

    for url in START_URLS:
        normalized = normalize_url(url)

        if normalized:
            queue.append(normalized)

    visited = set()
    last_crawl = {}

    # Resume from previously saved index
    try:
        with open("data/index.json", "r", encoding="utf-8") as file:
            pages = json.load(file)
        if not isinstance(pages, list):
            pages = []
    except (FileNotFoundError, json.JSONDecodeError):
        pages = []

    indexed_urls = {
        normalize_url(page.get("url", ""))
        for page in pages
        if page.get("url")
    }

    domain_counts = {}
    for page in pages:
        page_url = normalize_url(page.get("url", ""))
        if page_url:
            page_domain = urlparse(page_url).netloc
            domain_counts[page_domain] = domain_counts.get(page_domain, 0) + 1

    print(f"Resuming with {len(pages)} previously indexed pages.")

    allowed_domains = {
        urlparse(normalize_url(seed)).netloc
        for seed in START_URLS
        if normalize_url(seed)
    }

    while queue and len(pages) < MAX_PAGES:
        url = queue.popleft()

        if url in visited:
            continue

        visited.add(url)

        domain = urlparse(url).netloc

        if domain not in allowed_domains:
            continue

        if domain_counts.get(domain, 0) >= MAX_PAGES_PER_DOMAIN:
            continue

        if domain in last_crawl:
            wait_time = CRAWL_DELAY - (time.time() - last_crawl[domain])

            if wait_time > 0:
                time.sleep(wait_time)

        parser = get_robots_parser(url)

        if parser is None:
            print(f"Skipping: robots.txt unavailable for {domain}")
            continue

        if not parser.can_fetch(HEADERS["User-Agent"], url):
            print(f"Blocked by robots.txt: {url}")
            continue

        print(f"Crawling: {url}")

        last_crawl[domain] = time.time()

        page, links = crawl_website(url)

        if not page:
            continue

        final_url = normalize_url(page.get("url", ""))
        final_domain = urlparse(final_url).netloc if final_url else ""

        if final_domain not in allowed_domains:
            print(f"Redirected outside approved domains: {final_url}")
            continue

        if domain_counts.get(final_domain, 0) >= MAX_PAGES_PER_DOMAIN:
            continue

        if final_url in indexed_urls:
            print(f"Duplicate skipped: {final_url}")
            continue

        indexed_urls.add(final_url)
        domain_counts[final_domain] = domain_counts.get(final_domain, 0) + 1

        pages.append(page)
        print(f"Collected: {page['title']}")

        # Save progress after every 25 collected pages
        if len(pages) % 25 == 0:
            with open("data/index.json", "w", encoding="utf-8") as file:
                json.dump(pages, file, indent=4, ensure_ascii=False)
            print(f"Checkpoint saved: {len(pages)} pages")

        current_domain = urlparse(page["url"]).netloc

        for link in links:
            link_domain = urlparse(link).netloc

            if (
                link_domain in allowed_domains
                and domain_counts.get(link_domain, 0) < MAX_PAGES_PER_DOMAIN
                and link not in visited
                and link not in queue
            ):
                queue.append(link)

    with open("data/index.json", "w", encoding="utf-8") as file:
        json.dump(pages, file, indent=4, ensure_ascii=False)

    print("\nSEARCHX CRAWLER COMPLETED")
    print(f"Total pages indexed: {len(pages)}")
    print("Index saved to data/index.json")


if __name__ == "__main__":
    run_crawler()
