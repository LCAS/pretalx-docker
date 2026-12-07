"""Pure helpers for flattening and aggregating review data (no I/O)."""

from __future__ import annotations

from typing import Any, Iterable, Optional

INACTIVE_STATES = {"withdrawn", "canceled", "draft"}
BASE_COLUMNS = ["id", "submission", "title", "reviewer", "score"]


def _ref_code(value: Any) -> str:
    """Return the code of an expanded object or the plain code string."""
    if isinstance(value, dict):
        return str(value.get("code") or value.get("id") or "")
    return "" if value is None else str(value)


def _localized(value: Any) -> str:
    if isinstance(value, dict):
        for candidate in value.values():
            if candidate:
                return str(candidate)
        return ""
    return "" if value is None else str(value)


def category_name(score: dict) -> str:
    category = score.get("category")
    if isinstance(category, dict):
        name = _localized(category.get("name"))
        if name:
            return name
        return str(category.get("id", ""))
    return "" if category is None else str(category)


def flatten_review(
    review: dict,
    reviewer_names: Optional[dict[str, str]] = None,
    include_text: bool = False,
) -> dict:
    """Flatten a review into one row with one column per score category."""
    submission = review.get("submission")
    user = review.get("user")
    reviewer_code = _ref_code(user)
    name = ""
    if isinstance(user, dict):
        name = _localized(user.get("name"))
    if not name and reviewer_names:
        name = reviewer_names.get(reviewer_code, "")
    title = _localized(submission.get("title")) if isinstance(submission, dict) else ""
    text = review.get("text")
    row: dict[str, Any] = {
        "id": review.get("id"),
        "submission": _ref_code(submission),
        "title": title,
        "reviewer": f"{reviewer_code} ({name})" if name else reviewer_code,
        "score": review.get("score"),
    }
    for score in review.get("scores") or []:
        row[category_name(score)] = score.get("value")
    row["has_text"] = bool(text and str(text).strip())
    if include_text:
        row["text"] = text or ""
    return row


def flatten_reviews(
    reviews: Iterable[dict],
    reviewer_names: Optional[dict[str, str]] = None,
    include_text: bool = False,
) -> tuple[list[dict], list[str]]:
    """Flatten reviews and return (rows, columns) with a consistent column set."""
    rows = [flatten_review(r, reviewer_names, include_text) for r in reviews]
    fixed = BASE_COLUMNS
    trailing = ["has_text"] + (["text"] if include_text else [])
    categories: list[str] = []
    for row in rows:
        for key in row:
            if key not in fixed and key not in trailing and key not in categories:
                categories.append(key)
    columns = fixed + categories + trailing
    return [{c: row.get(c, "") for c in columns} for row in rows], columns


def _to_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def aggregate_status(reviews: Iterable[dict], submissions: Iterable[dict]) -> list[dict]:
    """One row per submission: review count, reviewers, mean score, has_none."""
    by_submission: dict[str, list[dict]] = {}
    for review in reviews:
        by_submission.setdefault(_ref_code(review.get("submission")), []).append(review)
    rows = []
    seen: set[str] = set()
    for submission in submissions:
        code = _ref_code(submission)
        seen.add(code)
        rows.append(_status_row(code, _localized(submission.get("title")), by_submission.get(code, [])))
    for code, items in by_submission.items():
        if code not in seen:
            rows.append(_status_row(code, "", items))
    return rows


def _status_row(code: str, title: str, items: list[dict]) -> dict:
    scores = [s for s in (_to_float(r.get("score")) for r in items) if s is not None]
    reviewers = sorted({_ref_code(r.get("user")) for r in items} - {""})
    return {
        "submission": code,
        "title": title,
        "reviews": len(items),
        "reviewers": ", ".join(reviewers),
        "mean_score": round(sum(scores) / len(scores), 2) if scores else "",
        "no_reviews": not items,
    }


def reviewers_without_reviews(
    teams: Iterable[dict], users: Iterable[dict], reviews: Iterable[dict]
) -> list[dict]:
    """Members of reviewer teams (is_reviewer) with no review in ``reviews``."""
    reviewed = {_ref_code(r.get("user")) for r in reviews}
    names = {u.get("code"): u.get("name") or "" for u in users}
    members: list[str] = []
    for team in teams:
        if not team.get("is_reviewer"):
            continue
        for member in team.get("members") or []:
            code = _ref_code(member)
            if code and code not in members:
                members.append(code)
    return [
        {"reviewer": code, "name": names.get(code, "")}
        for code in members
        if code not in reviewed
    ]


def filter_by_state(reviews: Iterable[dict], states: list[str]) -> list[dict]:
    """Client-side submission-state filter; needs expand=submission."""
    wanted = set(states)
    return [
        r
        for r in reviews
        if isinstance(r.get("submission"), dict) and r["submission"].get("state") in wanted
    ]
