"""Scheme discovery, filtering, natural-language search, and recently-viewed tracking."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.scheme import RecentlyViewedScheme, Scheme


def list_and_search_schemes(
    db: Session,
    q: Optional[str] = None,
    state: Optional[str] = None,
    government_level: Optional[str] = None,
    category: Optional[str] = None,
    occupation: Optional[str] = None,
    benefit_type: Optional[str] = None,
    featured_only: bool = False,
) -> List[Scheme]:
    """Filter and search active schemes by structured attributes and natural-language terms."""
    query = db.query(Scheme).filter(Scheme.status == "active")

    if government_level and government_level.lower() != "all":
        query = query.filter(Scheme.government_level.ilike(government_level))

    if state and state.lower() not in ("all", "all india"):
        query = query.filter(
            or_(Scheme.state_name.ilike("All India"), Scheme.state_name.ilike(f"%{state}%"))
        )

    if category and category.lower() != "all":
        query = query.filter(Scheme.category.ilike(f"%{category}%"))

    if benefit_type and benefit_type.lower() != "all":
        query = query.filter(Scheme.benefit_type.ilike(f"%{benefit_type}%"))

    if featured_only:
        query = query.filter(Scheme.is_featured.is_(True))

    schemes = query.order_by(Scheme.is_featured.desc(), Scheme.name.asc()).all()

    if occupation and occupation.lower() != "all":
        occ_lower = occupation.lower().replace("_", " ")
        occ_aliases = {
            "farmer": ["farmer", "agriculture", "kisan"],
            "student": ["student", "college", "university", "scholarship"],
            "street vendor": ["street vendor", "vendor", "hawker"],
            "senior citizen": ["senior", "pension", "70"],
        }
        terms = occ_aliases.get(occ_lower, [occ_lower])
        schemes = [
            s
            for s in schemes
            if any(
                t in f"{s.target_beneficiaries} {s.short_description} {s.eligibility_summary}".lower()
                for t in terms
            )
            or s.id in ("PM_JAY", "PMAY_U_2", "ATAL_PENSION")
        ]

    if q and q.strip():
        raw_tokens = [tok.strip().lower() for tok in q.strip().split() if len(tok.strip()) >= 2]
        # Expand Hindi/Hinglish search hints so natural-language queries match English fields too
        synonym_map = {
            "kisan": ["farmer", "kisan", "agriculture"],
            "किसान": ["farmer", "kisan", "agriculture"],
            "student": ["student", "scholarship", "college"],
            "छात्र": ["student", "scholarship", "college"],
            "scholarship": ["scholarship", "nsp", "pm-usp"],
            "छात्रवृत्ति": ["scholarship", "nsp", "pm-usp"],
            "health": ["health", "hospital", "ayushman", "pm-jay"],
            "स्वास्थ्य": ["health", "hospital", "ayushman"],
            "house": ["housing", "pucca", "awas", "pmay"],
            "आवास": ["housing", "pucca", "awas", "pmay"],
            "pension": ["pension", "atal", "retirement"],
            "पेंशन": ["pension", "atal"],
            "girl": ["girl", "sukanya", "daughter"],
            "बेटी": ["girl", "sukanya"],
            "vendor": ["vendor", "svanidhi", "street"],
        }
        stopwords = {"scheme", "schemes", "yojana", "government", "govt", "india", "for", "and", "the", "pradhan", "mantri", "mukhyamantri"}
        distinctive_tokens = [tok for tok in raw_tokens if len(tok) >= 3 and tok not in stopwords]
        expanded_terms = set(raw_tokens)
        for tok in raw_tokens:
            if tok in synonym_map:
                expanded_terms.update(synonym_map[tok])

        scored = []
        min_distinctive_hits = max(1, (len(distinctive_tokens) * 2 + 2) // 3) if len(distinctive_tokens) >= 3 else 1
        for s in schemes:
            haystack = (
                f"{s.id} {s.name} {s.name_hi} {s.state_name} {s.short_description} {s.short_description_hi} "
                f"{s.category} {s.department} {s.target_beneficiaries} {s.benefits} {s.eligibility_summary}"
            ).lower()
            distinctive_hits = sum(1 for tok in distinctive_tokens if tok in haystack)
            score = sum(1 for term in expanded_terms if term in haystack)
            if score > 0 and (len(distinctive_tokens) < 3 or distinctive_hits >= min_distinctive_hits):
                scored.append((score, s))
        scored.sort(key=lambda pair: (-pair[0], pair[1].name))
        schemes = [pair[1] for pair in scored]

    return schemes


def get_related_schemes(db: Session, scheme: Scheme, limit: int = 3) -> List[Scheme]:
    """Return related active schemes in same category or featured alternatives."""
    same_cat = (
        db.query(Scheme)
        .filter(Scheme.status == "active", Scheme.id != scheme.id, Scheme.category == scheme.category)
        .limit(limit)
        .all()
    )
    if len(same_cat) >= limit:
        return same_cat
    existing_ids = {s.id for s in same_cat} | {scheme.id}
    others = (
        db.query(Scheme)
        .filter(Scheme.status == "active", ~Scheme.id.in_(existing_ids))
        .order_by(Scheme.is_featured.desc())
        .limit(limit - len(same_cat))
        .all()
    )
    return same_cat + others


def record_scheme_view(db: Session, user_id: int, scheme_id: str) -> None:
    """Record or refresh a user's recently viewed scheme timestamp."""
    existing = (
        db.query(RecentlyViewedScheme)
        .filter(
            RecentlyViewedScheme.user_id == user_id,
            RecentlyViewedScheme.scheme_id == scheme_id,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if existing:
        existing.viewed_at = now
    else:
        db.add(RecentlyViewedScheme(user_id=user_id, scheme_id=scheme_id, viewed_at=now))
    db.commit()
