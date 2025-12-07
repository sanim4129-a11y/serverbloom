"""
searchtool.py

Lightweight CrewAI-compatible search tools (no OpenAI quota required).

Provides:
  - SimpleWebsiteSearchTool    : scrape a webpage and return snippets matching a query
  - SimplePDFSearchTool        : search a local PDF file for matching lines
  - DuckDuckGoWebSearchTool    : free web search using duckduckgo-search
  - SimpleGoogleSearchTool     : free (unofficial) google search using googlesearch-python

Each tool's _run(...) returns a dictionary:
  {
    "success": True|False,
    "source": "<tool-name>",
    "meta": { ... },       # title, url/path, etc
    "snippets": [ ... ],   # list of textual snippets or search results
    "error": None|string   # error string if failed
  }
"""

from typing import Any, Dict, List, Optional
import requests
import logging
import re

# CrewAI BaseTool import (fallback to placeholder for safety/testing)
try:
    from crewai.tools import BaseTool
except Exception:
    class BaseTool:  # type: ignore
        pass

# Optional dependencies
try:
    from bs4 import BeautifulSoup
except Exception:
    BeautifulSoup = None

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None

try:
    from duckduckgo_search import DDGS
except Exception:
    DDGS = None

try:
    # googlesearch-python provides `search` function
    from googlesearch import search as google_search_func
except Exception:
    google_search_func = None

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _safe_sentences(text: str) -> List[str]:
    """Very small sentence splitter (works for most web text)."""
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    # Split on sentence-end punctuation while keeping it readable
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if s.strip()]


def _match_snippets_from_sentences(sentences: List[str], query: str, max_snippets: int = 6) -> List[str]:
    q = query.lower().strip()
    snippets: List[str] = []
    # Exact phrase first
    for s in sentences:
        if q in s.lower():
            snippets.append(s)
            if len(snippets) >= max_snippets:
                return snippets
    # If not enough, include sentences with any token match
    tokens = [t for t in re.split(r'\W+', q) if len(t) > 2]
    if tokens and len(snippets) < max_snippets:
        for s in sentences:
            lower = s.lower()
            if any(tok in lower for tok in tokens) and s not in snippets:
                snippets.append(s)
                if len(snippets) >= max_snippets:
                    break
    return snippets


class SimpleWebsiteSearchTool(BaseTool):
    """Scrape a URL, extract text, and return snippets containing the search_query."""

    # Annotate as instance fields (str) so CrewAI / pydantic can set them on the instance.
    name: str = "SimpleWebsiteSearchTool"
    description: str = "Fetches a webpage and returns textual snippets that match the search query."

    def _run(self, search_query: str, website: str, max_snippets: int = 6, timeout: int = 12) -> Dict[str, Any]:
        try:
            resp = requests.get(
                website,
                headers={"User-Agent": "Mozilla/5.0 (compatible; SimpleWebsiteSearchTool/1.0)"},
                timeout=timeout,
            )
            resp.raise_for_status()
            html = resp.text
            title: Optional[str] = None
            if BeautifulSoup:
                soup = BeautifulSoup(html, "html.parser")
                # Remove scripts/styles
                for tag in soup(["script", "style", "noscript"]):
                    tag.decompose()
                title = soup.title.string.strip() if soup.title and soup.title.string else None
                text = soup.get_text(separator=" ", strip=True)
            else:
                # fallback to raw HTML if bs4 not available
                text = re.sub(r'<[^>]+>', " ", html)
                text = re.sub(r'\s+', " ", text).strip()

            sentences = _safe_sentences(text)
            snippets = _match_snippets_from_sentences(sentences, search_query, max_snippets=max_snippets)
            if not snippets:
                # Return leading paragraphs if no matches
                snippets = sentences[:max_snippets]

            return {
                "success": True,
                "source": "simple_website",
                "meta": {"url": resp.url, "title": title},
                "snippets": snippets,
                "error": None,
            }

        except Exception as e:
            logger.exception("SimpleWebsiteSearchTool failed for %s: %s", website, e)
            return {"success": False, "source": "simple_website", "meta": {"url": website}, "snippets": [], "error": str(e)}


class SimplePDFSearchTool(BaseTool):
    """Search a local PDF file for lines containing the search_query."""

    name: str = "SimplePDFSearchTool"
    description: str = "Searches a local PDF file and returns lines/sentences matching query."

    def _run(self, search_query: str, pdf_path: str, max_matches: int = 20) -> Dict[str, Any]:
        if not fitz:
            return {
                "success": False,
                "source": "simple_pdf",
                "meta": {"path": pdf_path},
                "snippets": [],
                "error": "PyMuPDF not installed. Run 'pip install pymupdf'.",
            }
        try:
            doc = fitz.open(pdf_path)
            matches: List[str] = []
            for page_num, page in enumerate(doc, start=1):
                text = page.get_text()
                if not text:
                    continue
                for line in text.splitlines():
                    if search_query.lower() in line.lower():
                        snippet = f"(p{page_num}) {line.strip()}"
                        matches.append(snippet)
                        if len(matches) >= max_matches:
                            break
                if len(matches) >= max_matches:
                    break
            doc.close()
            return {
                "success": True,
                "source": "simple_pdf",
                "meta": {"path": pdf_path},
                "snippets": matches or ["No matches found."],
                "error": None,
            }
        except Exception as e:
            logger.exception("SimplePDFSearchTool error for %s: %s", pdf_path, e)
            return {"success": False, "source": "simple_pdf", "meta": {"path": pdf_path}, "snippets": [], "error": str(e)}


class DuckDuckGoWebSearchTool(BaseTool):
    """Perform free web search using duckduckgo-search and return top results."""

    name: str = "DuckDuckGoWebSearchTool"
    description: str = "Performs free DuckDuckGo web search and returns title/url/snippet for top results."

    def _run(self, search_query: str, max_results: int = 5) -> Dict[str, Any]:
        if not DDGS:
            return {
                "success": False,
                "source": "duckduckgo",
                "meta": {},
                "snippets": [],
                "error": "duckduckgo-search not installed. Run 'pip install duckduckgo-search'.",
            }
        try:
            results: List[Dict[str, str]] = []
            with DDGS() as ddg:
                for r in ddg.text(search_query, max_results=max_results):
                    # ddg.text returns dicts with keys 'title','href','body' (varies by version)
                    title = r.get("title") or ""
                    href = r.get("href") or ""
                    body = r.get("body") or ""
                    results.append({"title": title, "url": href, "snippet": body})
            return {"success": True, "source": "duckduckgo", "meta": {"query": search_query}, "snippets": results, "error": None}
        except Exception as e:
            logger.exception("DuckDuckGoWebSearchTool failed: %s", e)
            return {"success": False, "source": "duckduckgo", "meta": {"query": search_query}, "snippets": [], "error": str(e)}


class SimpleGoogleSearchTool(BaseTool):
    """
    Unofficial Google Search tool using googlesearch-python.
    Note: This scrapes the public search results and is subject to Google's rate limiting.
    """

    name: str = "SimpleGoogleSearchTool"
    description: str = "Performs an unofficial Google search (googlesearch-python) and returns top result URLs."

    def _run(self, search_query: str, max_results: int = 5) -> Dict[str, Any]:
        if not google_search_func:
            return {
                "success": False,
                "source": "google_unofficial",
                "meta": {},
                "snippets": [],
                "error": "googlesearch-python not installed. Run 'pip install googlesearch-python'.",
            }
        try:
            urls: List[str] = []
            for url in google_search_func(search_query, num=max_results, stop=max_results):
                urls.append(url)
            formatted = [{"rank": i + 1, "url": u} for i, u in enumerate(urls)]
            return {"success": True, "source": "google_unofficial", "meta": {"query": search_query}, "snippets": formatted, "error": None}
        except Exception as e:
            logger.exception("SimpleGoogleSearchTool failed: %s", e)
            return {"success": False, "source": "google_unofficial", "meta": {"query": search_query}, "snippets": [], "error": str(e)}


# Optional convenience: factory to create instances quickly
def create_default_search_tools() -> Dict[str, Any]:
    return {
        "web": SimpleWebsiteSearchTool(),
        "pdf": SimplePDFSearchTool(),
        "duck": DuckDuckGoWebSearchTool(),
        "google": SimpleGoogleSearchTool(),
    }


# Example usage (for quick local testing)
if __name__ == "__main__":
    tools = create_default_search_tools()
    print(tools["duck"]._run("polymerase chain reaction", max_results=3))
    # If you want to test website scraping:
    # print(tools["web"]._run("polymerase chain reaction", "https://en.wikipedia.org/wiki/Polymerase_chain_reaction"))
