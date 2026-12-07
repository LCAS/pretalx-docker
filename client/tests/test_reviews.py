from pretalx_client.formatting import rows_to_csv
from pretalx_client.reviews import (
    aggregate_status,
    filter_by_state,
    flatten_reviews,
    reviewers_without_reviews,
)

REVIEWS = [
    {
        "id": 1,
        "submission": {"code": "AAA", "title": "Talk A", "state": "submitted"},
        "user": {"code": "R1", "name": "Rita"},
        "text": "good",
        "score": "3.5",
        "scores": [
            {"id": 1, "category": {"id": 1, "name": {"en": "Quality"}}, "value": "4"},
            {"id": 2, "category": {"id": 2, "name": {"en": "Impact"}}, "value": "3"},
        ],
    },
    {
        "id": 2,
        "submission": {"code": "AAA", "title": "Talk A", "state": "submitted"},
        "user": "R2",
        "text": "",
        "score": "2.5",
        "scores": [{"id": 3, "category": {"id": 1, "name": "Quality"}, "value": "2"}],
    },
]
SUBMISSIONS = [
    {"code": "AAA", "title": "Talk A", "state": "submitted"},
    {"code": "BBB", "title": "Talk B", "state": "submitted"},
]


def test_flatten_columns_and_text():
    rows, columns = flatten_reviews(REVIEWS, {"R2": "Ron"}, include_text=True)
    assert columns == ["id", "submission", "title", "reviewer", "score", "Quality", "Impact", "has_text", "text"]
    assert rows[0]["reviewer"] == "R1 (Rita)"
    assert rows[1]["reviewer"] == "R2 (Ron)"
    assert rows[1]["Impact"] == ""
    assert rows[0]["has_text"] is True and rows[1]["has_text"] is False


def test_csv_has_header_and_rows():
    rows, columns = flatten_reviews(REVIEWS, include_text=True)
    lines = rows_to_csv(rows, columns).strip().splitlines()
    assert len(lines) == 3
    assert lines[0].startswith("id,submission,title")


def test_status_includes_unreviewed():
    rows = aggregate_status(REVIEWS, SUBMISSIONS)
    assert rows[0]["reviews"] == 2 and rows[0]["mean_score"] == 3.0
    assert rows[0]["reviewers"] == "R1, R2"
    assert rows[1]["reviews"] == 0 and rows[1]["no_reviews"] is True


def test_reviewers_without_reviews():
    teams = [
        {"is_reviewer": True, "members": ["R1", "R3"]},
        {"is_reviewer": False, "members": ["X"]},
    ]
    users = [{"code": "R3", "name": "Rob"}]
    assert reviewers_without_reviews(teams, users, REVIEWS) == [{"reviewer": "R3", "name": "Rob"}]


def test_filter_by_state():
    assert len(filter_by_state(REVIEWS, ["submitted"])) == 2
    assert filter_by_state(REVIEWS, ["accepted"]) == []
