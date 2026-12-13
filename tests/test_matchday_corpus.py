import json

from datasheet_agent.matchday.corpus import DATA_DIR, KINDS, load_corpus
from datasheet_agent.matchday.fixtures import FixtureStore

REAL_WORLD = [
    "inter miami",
    "la galaxy",
    "lafc",
    "seattle sounders",
    "atlanta united",
    "toronto fc",
    "new york city fc",
    "red bulls",
    "real madrid",
    "barcelona",
    "manchester",
    "liverpool",
    "arsenal",
    "chelsea",
    "messi",
    "mls",
]


def test_corpus_shape():
    docs = load_corpus()
    assert len(docs) == 44
    counts = {}
    for d in docs:
        assert d.kind in KINDS
        counts[d.kind] = counts.get(d.kind, 0) + 1
    assert counts == {"match_report": 10, "transcript": 8, "clip": 10, "ops": 8, "faq": 8}


def test_corpus_is_fictional():
    blob = json.dumps([d.__dict__ for d in load_corpus()], default=str).lower()
    blob += (DATA_DIR / "fixtures.json").read_text().lower()
    for marker in REAL_WORLD:
        assert marker not in blob, f"real-world marker leaked into corpus: {marker}"


def test_fixtures_consistent_with_scorers():
    fx = FixtureStore()
    for r in fx.results:
        home = sum(1 for s in r["scorers"] if s["club"] == r["home"])
        away = sum(1 for s in r["scorers"] if s["club"] == r["away"])
        assert (home, away) == (r["home_goals"], r["away_goals"])
        for s in r["scorers"]:
            assert s["club"] in (r["home"], r["away"])
