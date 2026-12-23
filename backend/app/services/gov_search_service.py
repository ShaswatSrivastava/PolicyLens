"""Live Official .gov.in / .nic.in Fallback Search Service.

Invoked when a citizen asks about or searches for a government scheme not yet
stored in the local PolicyLens SQL + ChromaDB catalog.

Rules:
- Strictly restricts all discovered URLs to verified Indian government domains
  (.gov.in, .nic.in, .org.in).
- Uses Gemini Google Search Grounding when GEMINI_API_KEY is configured.
- Uses direct HTTP lookup on official Indian government portals when offline or
  when GEMINI_API_KEY is absent, never fabricating unverified eligibility thresholds.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, urlparse

import httpx

from app.core.config import get_settings
from app.services.scheme_ingestor import _strip_html

logger = logging.getLogger(__name__)

TRUSTED_GOV_DOMAINS = (".gov.in", ".nic.in", ".org.in")


def is_trusted_gov_domain(url: str) -> bool:
    """Ensure URL belongs strictly to an official .gov.in / .nic.in / .org.in domain."""
    try:
        host = (urlparse(url).hostname or "").lower()
        return any(host.endswith(suffix) for suffix in TRUSTED_GOV_DOMAINS)
    except Exception:
        return False


class GovSearchService:
    """Searches official .gov.in / .nic.in resources when local RAG/SQL has no match."""

    def __init__(self):
        self.settings = get_settings()

    def search_official_sources(self, query: str, max_results: int = 4) -> Dict[str, Any]:
        """Search official Indian government portals for an unlisted scheme query."""
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return {"results": [], "search_mode": "empty_query", "note": ""}

        # Tier 1: Gemini with Google Search Grounding (restricted to .gov.in / .nic.in)
        if self.settings.gemini_configured:
            grounded = self._search_with_gemini_grounding(cleaned_query, max_results=max_results)
            if grounded["results"]:
                return grounded

        # Tier 2: Direct HTTP probe to official Indian government search/directory portals
        return self._search_official_portals_http(cleaned_query, max_results=max_results)

    def _search_with_gemini_grounding(self, query: str, max_results: int = 4) -> Dict[str, Any]:
        """Use Google Gemini Search Grounding scoped to Indian government portals."""
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.settings.normalized_gemini_key)
            prompt = (
                "Search ONLY official Indian government websites (site:gov.in OR site:nic.in OR myscheme.gov.in) "
                f"for the welfare scheme query: '{query}'.\n"
                "Do NOT invent any eligibility rule or income limit that is not directly stated on the official portal. "
                "Provide a concise factual summary including the administering ministry/state, key benefits, "
                "and official portal URL."
            )
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.1,
                ),
            )

            results: List[Dict[str, Any]] = []
            candidates = getattr(response, "candidates", None) or []
            if candidates:
                grounding = getattr(candidates[0], "grounding_metadata", None)
                chunks = getattr(grounding, "grounding_chunks", None) or []
                for chunk in chunks:
                    web = getattr(chunk, "web", None)
                    if not web:
                        continue
                    uri = getattr(web, "uri", "") or ""
                    title = getattr(web, "title", "") or "Official Government Source"
                    if uri and is_trusted_gov_domain(uri):
                        results.append(
                            {
                                "title": title,
                                "official_url": uri,
                                "domain": urlparse(uri).hostname or "gov.in",
                                "snippet": (getattr(response, "text", "") or "")[:450],
                                "raw_text_for_ingest": (getattr(response, "text", "") or "")[:3000],
                                "verified_domain": True,
                            }
                        )
                    if len(results) >= max_results:
                        break

            return {
                "results": results,
                "search_mode": "gemini_gov_grounding",
                "summary_text": getattr(response, "text", "") or "",
                "note": "" if results else "Gemini Search Grounding found no matching .gov.in portal page.",
            }
        except Exception as exc:
            logger.warning("Gemini Search Grounding unavailable: %s", exc)
            return {"results": [], "search_mode": "gemini_grounding_error", "note": str(exc)}

    def _search_official_portals_http(self, query: str, max_results: int = 4) -> Dict[str, Any]:
        """Fallback live probe against National Portal of India & MyScheme official links."""
        results: List[Dict[str, Any]] = []
        encoded = quote_plus(query)
        headers = {"User-Agent": "PolicyLens-GovSearch/1.0 (+https://policylens.local)"}

        # Query National Portal of India search cleanly
        india_gov_search_url = f"https://www.india.gov.in/search/node?keys={encoded}"
        try:
            with httpx.Client(timeout=8.0, follow_redirects=True, headers=headers) as client:
                resp = client.get(india_gov_search_url)
                if resp.status_code == 200 and "<html" in resp.text[:600].lower():
                    # Extract official search result anchors (<h3 class="title"><a href="...">Title</a>)
                    links = re.findall(
                        r'(?is)<a[^>]+href=["\'](https?://[^"\']+)["\'][^>]*>(.*?)</a>',
                        resp.text,
                    )
                    seen_urls = set()
                    for href, raw_title in links:
                        clean_title = _strip_html(raw_title)
                        if (
                            href not in seen_urls
                            and len(clean_title) >= 6
                            and is_trusted_gov_domain(href)
                            and any(
                                tok in clean_title.lower()
                                for tok in re.findall(r"[a-zA-Z0-9]{3,}", query.lower())
                            )
                        ):
                            seen_urls.add(href)
                            results.append(
                                {
                                    "title": clean_title[:160],
                                    "official_url": href,
                                    "domain": urlparse(href).hostname or "india.gov.in",
                                    "snippet": f"Official government result from india.gov.in matching '{query}'. Click 'Save to PolicyLens Database' to ingest full scheme guidelines.",
                                    "raw_text_for_ingest": f"Scheme Name: {clean_title}\nOfficial Portal: {href}\nQuery Context: Discovered from india.gov.in for '{query}'. Verify full operational rules on official portal.",
                                    "verified_domain": True,
                                }
                            )
                        if len(results) >= max_results:
                            break
        except Exception as exc:
            logger.info("Direct india.gov.in probe unavailable (%s)", exc)

        if not results:
            # Provide direct verified .gov.in portal search references without fabricating scheme facts
            results = [
                {
                    "title": f"MyScheme Official Search: {query}",
                    "official_url": f"https://www.myscheme.gov.in/search?q={encoded}",
                    "domain": "www.myscheme.gov.in",
                    "snippet": (
                        f"'{query}' is not currently indexed in the local PolicyLens database, and live portal scraping did not return a static summary. "
                        "Open the verified MyScheme.gov.in or India.gov.in search link to inspect official rules, or save this reference to track/ingest it."
                    ),
                    "raw_text_for_ingest": (
                        f"Scheme Name: {query}\n"
                        f"Official Portal: https://www.myscheme.gov.in/search?q={encoded}\n"
                        "Department: Government of India (Requires Official Verification)\n"
                        f"Overview: Citizen inquiry for {query}. Guidelines pending verification from myscheme.gov.in."
                    ),
                    "verified_domain": True,
                },
                {
                    "title": f"National Portal of India Search: {query}",
                    "official_url": india_gov_search_url,
                    "domain": "www.india.gov.in",
                    "snippet": "Official Government of India portal search index for central and state citizen welfare schemes.",
                    "raw_text_for_ingest": (
                        f"Scheme Name: {query}\n"
                        f"Official Portal: {india_gov_search_url}\n"
                        "Department: Government of India (National Portal)\n"
                        f"Overview: National Portal search result reference for {query}."
                    ),
                    "verified_domain": True,
                },
            ]
            return {
                "results": results[:max_results],
                "search_mode": "official_portal_referral",
                "summary_text": "",
                "note": "No matching scheme found in local catalog; returning official .gov.in portal search links without inventing eligibility criteria.",
            }

        return {
            "results": results,
            "search_mode": "india_gov_live_search",
            "summary_text": "",
            "note": f"Discovered {len(results)} official .gov.in reference(s) for '{query}'.",
        }
