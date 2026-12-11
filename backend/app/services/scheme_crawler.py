"""Bulk Scheme Crawler & Automated Portal Sync Worker (CSV, JSON, and .gov.in portals).

Supports:
1. Importing structured CSV / JSON datasets (e.g. data.gov.in / myScheme exports).
2. Crawling / syncing official Indian government portal URLs or RSS feeds.
3. Indexing all ingested schemes into SQLAlchemy (PostgreSQL / SQLite) and ChromaDB.

Can run both via FastAPI background/route calls and directly as a CLI worker:
    python -m app.services.scheme_crawler --json path/to/schemes.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.eligibility import EligibilityRule
from app.models.scheme import Scheme, SchemeDocument
from app.services.rag_service import RAGService
from app.services.scheme_ingestor import SchemeIngestor, _strip_html

logger = logging.getLogger(__name__)

OFFICIAL_GOV_SUFFIXES = (".gov.in", ".nic.in", ".org.in", ".ac.in", "myscheme.gov.in", "pib.gov.in", "india.gov.in")

DEFAULT_OFFICIAL_FEEDS: List[Dict[str, str]] = [
    {
        "label": "MyScheme Central Welfare Portal",
        "url": "https://www.myscheme.gov.in",
        "government_level": "Central",
        "state_name": "All India",
    },
    {
        "label": "Press Information Bureau (PIB) Releases RSS",
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Reg=3",
        "government_level": "Central",
        "state_name": "All India",
    },
    {
        "label": "JanSamarth National Credit Portal",
        "url": "https://www.jansamarth.in",
        "government_level": "Central",
        "state_name": "All India",
    },
    {
        "label": "National Portal of India - Schemes",
        "url": "https://www.india.gov.in/my-government/schemes",
        "government_level": "Central",
        "state_name": "All India",
    },
]


def is_official_indian_gov_url(url: str) -> bool:
    """Validate that a URL points to a trusted Indian government or institutional domain."""
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()
        return parsed.scheme in ("http", "https") and any(
            host == suffix.lstrip(".") or host.endswith(suffix) for suffix in OFFICIAL_GOV_SUFFIXES
        )
    except Exception:
        return False


def _pick(row: Dict[str, Any], *keys: str, default: str = "") -> str:
    """Retrieve first non-empty string field matching case-insensitive column aliases."""
    lower_map = {str(k).strip().lower(): v for k, v in row.items()}
    for key in keys:
        val = lower_map.get(key.lower())
        if val is not None and str(val).strip():
            return str(val).strip()
    return default


@dataclass
class BatchImportSummary:
    source_name: str
    total_rows: int = 0
    imported_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    total_chunks_indexed: int = 0
    total_schemes_in_db: int = 0
    total_kb_docs_in_db: int = 0
    items: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_name": self.source_name,
            "total_rows": self.total_rows,
            "imported_count": self.imported_count,
            "skipped_count": self.skipped_count,
            "failed_count": self.failed_count,
            "total_chunks_indexed": self.total_chunks_indexed,
            "total_schemes_in_db": self.total_schemes_in_db,
            "total_kb_docs_in_db": self.total_kb_docs_in_db,
            "items": self.items,
        }


class SchemeCrawler:
    """Batch importer and portal crawler syncing schemes into SQL and ChromaDB."""

    def __init__(
        self,
        ingestor: Optional[SchemeIngestor] = None,
        rag_service: Optional[RAGService] = None,
    ):
        self.rag_service = rag_service or RAGService()
        self.ingestor = ingestor or SchemeIngestor(rag_service=self.rag_service)

    def _row_to_ingest_args(
        self,
        row: Dict[str, Any],
        default_category: Optional[str] = None,
        default_state: Optional[str] = None,
    ) -> Dict[str, Any]:
        name = _pick(row, "name", "scheme_name", "title", "scheme", "yojana_name")
        scheme_id = _pick(row, "id", "scheme_id", "code")
        official_url = _pick(
            row,
            "official_url",
            "source_url",
            "url",
            "portal_url",
            "link",
            default="https://www.myscheme.gov.in",
        )
        department = _pick(row, "department", "ministry", "nodal_department", default="Government of India")
        gov_level = _pick(row, "government_level", "level", default="Central")
        state_name = _pick(row, "state_name", "state", "ut", default=default_state or "All India")
        if state_name.lower() not in ("all india", "central", "") and gov_level.lower() == "central":
            gov_level = "State"

        category = _pick(row, "category", "sector", default=default_category or "Social Security & Pensions")
        benefits = _pick(row, "benefits", "benefit", "financial_assistance", "assistance")
        eligibility = _pick(row, "eligibility_summary", "eligibility", "criteria", "eligibility_criteria")
        description = _pick(row, "description", "short_description", "overview", "details")
        documents = _pick(row, "documents", "required_documents", "docs")

        composed_lines = [line for line in [
            f"Scheme Name: {name}" if name else "",
            f"Ministry / Department: {department}",
            f"Government Level: {gov_level} ({state_name})",
            f"Category: {category}",
            f"Overview: {description}" if description else "",
            f"Benefits: {benefits}" if benefits else "",
            f"Eligibility Criteria: {eligibility}" if eligibility else "",
            f"Required Documents: {documents}" if documents else "",
            f"Official Portal: {official_url}",
        ] if line]

        return {
            "scheme_id": scheme_id or None,
            "source_url": official_url,
            "raw_text": "\n".join(composed_lines),
            "category": category,
            "government_level": gov_level,
            "state_name": state_name,
        }

    def import_records(
        self,
        db: Session,
        records: List[Dict[str, Any]],
        source_name: str = "uploaded_dataset",
        default_category: Optional[str] = None,
        default_state: Optional[str] = None,
        language: str = "en",
        max_rows: int = 100,
    ) -> Dict[str, Any]:
        """Batch-ingest normalized dictionary records into SQL and ChromaDB."""
        summary = BatchImportSummary(source_name=source_name)
        slice_records = records[:max_rows]
        summary.total_rows = len(slice_records)

        for idx, row in enumerate(slice_records, start=1):
            if not isinstance(row, dict):
                summary.failed_count += 1
                summary.items.append({"row": idx, "status": "failed", "error": "Record must be an object"})
                continue

            args = self._row_to_ingest_args(
                row,
                default_category=default_category,
                default_state=default_state,
            )
            if not args["raw_text"] or len(args["raw_text"]) < 20:
                summary.skipped_count += 1
                summary.items.append({"row": idx, "status": "skipped", "error": "Insufficient scheme details"})
                continue

            try:
                res = self.ingestor.ingest(
                    db=db,
                    source_url=args["source_url"],
                    raw_text=args["raw_text"],
                    scheme_id=args["scheme_id"],
                    category=args["category"],
                    government_level=args["government_level"],
                    state_name=args["state_name"],
                    language=language,
                )
                # Preserve state restriction if row specified a state and heuristic parser omitted it
                if args["state_name"].lower() not in ("all india", ""):
                    rule_obj = db.query(EligibilityRule).filter(EligibilityRule.scheme_id == res["scheme_id"]).first()
                    if rule_obj and isinstance(rule_obj.rule_definition, dict):
                        inc = rule_obj.rule_definition.setdefault("inclusion", {"logic": "AND", "conditions": []})
                        conds = inc.setdefault("conditions", [])
                        if not any(c.get("field") == "state" for c in conds if isinstance(c, dict)):
                            conds.append(
                                {
                                    "field": "state",
                                    "operator": "eq",
                                    "value": args["state_name"],
                                    "description": f"Applicant must reside in {args['state_name']}",
                                    "description_hi": f"आवेदक {args['state_name']} का निवासी होना चाहिए",
                                    "missing_prompt": f"Select your state (requires {args['state_name']})",
                                    "missing_prompt_hi": f"अपना राज्य चुनें ({args['state_name']} आवश्यक)",
                                }
                            )
                            db.add(rule_obj)
                            db.commit()

                summary.imported_count += 1
                summary.total_chunks_indexed += int(res.get("chunks_indexed", 0))
                summary.items.append(
                    {
                        "row": idx,
                        "scheme_id": res["scheme_id"],
                        "name": res["name"],
                        "status": "imported",
                        "parser_mode": res["parser_mode"],
                        "chunks_indexed": res["chunks_indexed"],
                    }
                )
            except Exception as exc:
                logger.warning("Failed importing row %d: %s", idx, exc)
                summary.failed_count += 1
                summary.items.append({"row": idx, "status": "failed", "error": str(exc)})

        summary.total_schemes_in_db = db.query(Scheme).count()
        summary.total_kb_docs_in_db = db.query(SchemeDocument).count()
        return summary.to_dict()

    def import_csv_or_json(
        self,
        db: Session,
        file_bytes: bytes,
        filename: str,
        default_category: Optional[str] = None,
        default_state: Optional[str] = None,
        language: str = "en",
        max_rows: int = 100,
    ) -> Dict[str, Any]:
        """Parse an uploaded CSV or JSON dataset (data.gov.in / custom export) and batch ingest."""
        text = file_bytes.decode("utf-8-sig", errors="replace").strip()
        if not text:
            raise ValueError("Uploaded dataset file is empty.")

        lower_name = (filename or "").lower()
        records: List[Dict[str, Any]] = []

        if lower_name.endswith(".json") or text.startswith("[") or text.startswith("{"):
            parsed = json.loads(text)
            if isinstance(parsed, list):
                records = parsed
            elif isinstance(parsed, dict):
                for key in ("schemes", "records", "data", "items"):
                    if isinstance(parsed.get(key), list):
                        records = parsed[key]
                        break
                if not records and ("name" in parsed or "scheme_name" in parsed):
                    records = [parsed]
            if not records:
                raise ValueError("JSON file must be an array of schemes or contain a 'schemes'/'records' array.")
        else:
            reader = csv.DictReader(io.StringIO(text))
            records = [dict(r) for r in reader if any(str(v or "").strip() for v in r.values())]
            if not records:
                raise ValueError("CSV file has no valid data rows.")

        return self.import_records(
            db=db,
            records=records,
            source_name=filename,
            default_category=default_category,
            default_state=default_state,
            language=language,
            max_rows=max_rows,
        )

    def sync_from_official_sources(
        self,
        db: Session,
        urls: Optional[List[str]] = None,
        category_hint: Optional[str] = None,
        state_hint: Optional[str] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """Fetch official .gov.in / .nic.in portal pages or RSS feeds and ingest verified schemes."""
        targets: List[Dict[str, str]] = []
        if urls:
            for u in urls[:limit]:
                cleaned = u.strip()
                if not cleaned:
                    continue
                if not is_official_indian_gov_url(cleaned):
                    targets.append(
                        {
                            "label": cleaned,
                            "url": cleaned,
                            "rejected": "Only official Indian government (.gov.in / .nic.in / .org.in) URLs are allowed.",
                        }
                    )
                else:
                    targets.append(
                        {
                            "label": urlparse(cleaned).hostname or cleaned,
                            "url": cleaned,
                            "government_level": "State" if state_hint and state_hint.lower() != "all india" else "Central",
                            "state_name": state_hint or "All India",
                        }
                    )
        else:
            targets = DEFAULT_OFFICIAL_FEEDS[:limit]

        summary = BatchImportSummary(source_name="official_portal_crawler", total_rows=len(targets))
        headers = {
            "User-Agent": "PolicyLens-CivicCrawler/1.0 (+https://policylens.local; Public Welfare Discovery)",
            "Accept": "text/html,application/xml,application/json;q=0.9,*/*;q=0.8",
        }

        with httpx.Client(timeout=12.0, follow_redirects=True, headers=headers) as client:
            for idx, target in enumerate(targets, start=1):
                url = target["url"]
                if target.get("rejected"):
                    summary.failed_count += 1
                    summary.items.append({"row": idx, "url": url, "status": "rejected", "error": target["rejected"]})
                    continue

                try:
                    resp = client.get(url)
                    if resp.status_code >= 400:
                        summary.skipped_count += 1
                        summary.items.append(
                            {
                                "row": idx,
                                "url": url,
                                "status": "unavailable",
                                "error": f"Portal returned HTTP {resp.status_code}",
                            }
                        )
                        continue

                    content_type = resp.headers.get("content-type", "").lower()
                    body = resp.text

                    # Handle XML/RSS feeds (e.g., PIB RSS)
                    if "xml" in content_type or body.lstrip().startswith("<?xml") or "<rss" in body[:300].lower():
                        feed_records = self._extract_rss_scheme_records(body, default_url=url, limit=3)
                        if not feed_records:
                            summary.skipped_count += 1
                            summary.items.append(
                                {
                                    "row": idx,
                                    "url": url,
                                    "status": "no_welfare_items",
                                    "error": "No government scheme announcements matched in RSS feed.",
                                }
                            )
                            continue
                        sub_res = self.import_records(
                            db=db,
                            records=feed_records,
                            source_name=target.get("label", url),
                            default_category=category_hint,
                            default_state=state_hint or target.get("state_name"),
                            max_rows=3,
                        )
                        summary.imported_count += sub_res["imported_count"]
                        summary.total_chunks_indexed += sub_res["total_chunks_indexed"]
                        summary.items.extend(sub_res["items"])
                        continue

                    clean_text = _strip_html(body)
                    if len(clean_text) < 120 or "enable javascript" in clean_text.lower():
                        summary.skipped_count += 1
                        summary.items.append(
                            {
                                "row": idx,
                                "url": url,
                                "status": "js_rendered_or_minimal",
                                "error": "Portal uses dynamic JavaScript rendering or returned minimal static text; paste scheme guideline text or upload PDF/CSV.",
                            }
                        )
                        continue

                    ingested = self.ingestor.ingest(
                        db=db,
                        source_url=url,
                        raw_text=clean_text[:15000],
                        category=category_hint,
                        government_level=target.get("government_level"),
                        state_name=state_hint or target.get("state_name"),
                    )
                    summary.imported_count += 1
                    summary.total_chunks_indexed += int(ingested.get("chunks_indexed", 0))
                    summary.items.append(
                        {
                            "row": idx,
                            "url": url,
                            "scheme_id": ingested["scheme_id"],
                            "name": ingested["name"],
                            "status": "imported",
                            "parser_mode": ingested["parser_mode"],
                            "chunks_indexed": ingested["chunks_indexed"],
                        }
                    )
                except Exception as exc:
                    summary.skipped_count += 1
                    summary.items.append({"row": idx, "url": url, "status": "unreachable", "error": str(exc)})

        summary.total_schemes_in_db = db.query(Scheme).count()
        summary.total_kb_docs_in_db = db.query(SchemeDocument).count()
        return summary.to_dict()

    @staticmethod
    def _extract_rss_scheme_records(xml_text: str, default_url: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Extract scheme/welfare announcements from an official XML/RSS feed."""
        welfare_kw = ("yojana", "scheme", "pension", "scholarship", "kisan", "awas", "subsidy", "bima", "mission")
        records: List[Dict[str, Any]] = []
        try:
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                desc = _strip_html(item.findtext("description") or "")
                link = (item.findtext("link") or default_url).strip()
                combined = f"{title} {desc}".lower()
                if title and any(kw in combined for kw in welfare_kw):
                    records.append(
                        {
                            "name": title[:160],
                            "description": desc or title,
                            "official_url": link if is_official_indian_gov_url(link) else default_url,
                            "department": "Government of India (PIB Release)",
                            "government_level": "Central",
                            "state_name": "All India",
                        }
                    )
                if len(records) >= limit:
                    break
        except Exception:
            return []
        return records


def main() -> None:
    parser = argparse.ArgumentParser(description="PolicyLens Bulk Scheme Crawler & Importer CLI")
    parser.add_argument("--file", help="Path to CSV or JSON dataset to import")
    parser.add_argument("--url", action="append", help="Official .gov.in/.nic.in URL to crawl")
    parser.add_argument("--sync-official", action="store_true", help="Sync default official feeds")
    parser.add_argument("--state", default=None, help="Default state name")
    parser.add_argument("--category", default=None, help="Default category")
    args = parser.parse_args()

    crawler = SchemeCrawler()
    db = SessionLocal()
    try:
        if args.file:
            from pathlib import Path

            p = Path(args.file)
            result = crawler.import_csv_or_json(
                db=db,
                file_bytes=p.read_bytes(),
                filename=p.name,
                default_category=args.category,
                default_state=args.state,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif args.url or args.sync_official:
            result = crawler.sync_from_official_sources(
                db=db,
                urls=args.url,
                category_hint=args.category,
                state_hint=args.state,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            parser.print_help()
    finally:
        db.close()


if __name__ == "__main__":
    main()
