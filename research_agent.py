
import os
import time
from urllib.parse import urlparse, unquote

from ddgs import DDGS
from groq import Groq
from dotenv import load_dotenv


# -----------------------------
# CONFIGURATION
# -----------------------------

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found. Check your .env file.")

client = Groq(api_key=GROQ_API_KEY)


# -----------------------------
# URL VALIDATION
# -----------------------------

def is_valid_url(url):
    if not url:
        return False

    try:
        parsed = urlparse(unquote(url.strip()))

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and "." in parsed.netloc
        )

    except Exception:
        return False


# -----------------------------
# SEARCH QUERY FALLBACK
# -----------------------------

def make_search_queries(query):
    """
    Try the original query first, then a shorter keyword query.
    """

    words = query.strip().split()

    short_query = " ".join(words[:7])

    queries = [query.strip()]

    if short_query.lower() != query.strip().lower():
        queries.append(short_query)

    return queries


# -----------------------------
# WEB RESEARCH
# -----------------------------

def research_web(query, max_results=5, retries=2):

    results = []
    seen_urls = set()

    search_queries = make_search_queries(query)

    for search_query in search_queries:

        print(f"\nSearching: {search_query}")

        for attempt in range(1, retries + 1):

            try:
                print(f"Search attempt {attempt}/{retries}...")

                with DDGS() as ddgs:
                    search_results = list(
                        ddgs.text(
                            search_query,
                            max_results=max_results
                        )
                    )

                for item in search_results:

                    title = item.get("title", "").strip()
                    url = unquote(item.get("href", "").strip())
                    snippet = item.get("body", "").strip()

                    if not is_valid_url(url):
                        continue

                    if url in seen_urls:
                        continue

                    seen_urls.add(url)

                    results.append({
                        "title": title,
                        "url": url,
                        "snippet": snippet
                    })

                if results:
                    print(f"Found {len(results)} sources.")
                    return results[:max_results]

                print("No usable results. Trying again...")

            except Exception as error:

                print(
                    f"Search failed: "
                    f"{type(error).__name__}: {error}"
                )

            if attempt < retries:
                time.sleep(2)

    print("All search attempts failed.")
    return []


# -----------------------------
# AI RESEARCH SUMMARIZATION
# -----------------------------

def summarize_research(query, results):

    if not results:
        return "No valid web sources were found."

    research_data = ""

    for index, result in enumerate(results, start=1):

        research_data += (
            f"\nSOURCE {index}\n"
            f"Title: {result['title']}\n"
            f"URL: {result['url']}\n"
            f"Information: {result['snippet']}\n"
        )

    prompt = f"""
You are an expert AI research analyst.

Research topic: {query}

Analyse the following web search results and create
a clear, structured research report.

Use these sections:

1. Introduction
2. Key Findings
3. Important Developments
4. Analysis
5. Conclusion

Instructions:
- Use only information supported by the supplied sources.
- Do not invent facts, statistics, or developments.
- Clearly mention when information is insufficient.
- Explain important points in simple, professional language.
- Use Markdown headings, bullet points and tables where useful.
- Include source references using their source numbers.
- Do not create fake URLs.

IMPORTANT:
The supplied information consists of search-result snippets,
not necessarily complete webpage content.

SEARCH RESULTS:

{research_data}
"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful research analyst. "
                    "Never fabricate information or sources."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.3
    )

    return response.choices[0].message.content


# -----------------------------
# STANDALONE TEST
# -----------------------------

if __name__ == "__main__":

    query = input("What do you want to research? ").strip()

    if not query:
        print("Please enter a research query.")
        raise SystemExit(1)

    print("\nSearching the web...")

    sources = research_web(query, max_results=5)

    print(f"\nFound {len(sources)} valid sources.")

    if not sources:
        print("\nNo valid web sources were found.")
        raise SystemExit(0)

    print("\nGenerating AI research report...")

    try:
        report = summarize_research(query, sources)

        print("\n========== AI RESEARCH REPORT ==========\n")
        print(report)

    except Exception as error:
        print(
            f"\nAI summarization failed: "
            f"{type(error).__name__}: {error}"
        )

    print("\n========== SOURCE LINKS ==========\n")

    for index, source in enumerate(sources, start=1):
        print(f"{index}. {source['title']}")
        print(f"   {source['url']}\n")
