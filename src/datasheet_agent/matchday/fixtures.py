"""Structured fixture and result lookups over data/matchday/fixtures.json.

A deterministic query layer in the text-to-SQL spirit: a fixed set of typed
query functions over the structured store, each returning exact values. No
free-form query generation happens here, and none is claimed.
"""

import json
from pathlib import Path

from datasheet_agent.matchday.corpus import DATA_DIR


class FixtureStore:
    def __init__(self, path: Path | None = None):
        raw = json.loads((path or (DATA_DIR / "fixtures.json")).read_text())
        self.clubs: dict[str, dict] = raw["clubs"]
        self.results: list[dict] = raw["results"]
        self.fixtures: list[dict] = raw["fixtures"]
        self._code_by_name = {v["name"].lower(): k for k, v in self.clubs.items()}

    def club_code(self, name: str) -> str | None:
        n = name.strip().lower()
        if n in self._code_by_name:
            return self._code_by_name[n]
        for full, code in self._code_by_name.items():
            if n in full or full in n:
                return code
        return None

    def club_name(self, code: str) -> str:
        return self.clubs[code]["name"]

    def result_between(self, home: str, away: str) -> dict | None:
        h, a = self.club_code(home), self.club_code(away)
        if h is None or a is None:
            return None
        for r in self.results:
            if r["home"] == h and r["away"] == a:
                return r
        return None

    def score_between(self, home: str, away: str) -> str | None:
        r = self.result_between(home, away)
        if r is None:
            return None
        return (
            f"{self.club_name(r['home'])} {r['home_goals']}, "
            f"{self.club_name(r['away'])} {r['away_goals']}"
        )

    def attendance_between(self, home: str, away: str) -> int | None:
        r = self.result_between(home, away)
        return r["attendance"] if r else None

    def total_goals_between(self, home: str, away: str) -> int | None:
        r = self.result_between(home, away)
        return (r["home_goals"] + r["away_goals"]) if r else None

    def top_scorer(self) -> tuple[str, int]:
        counts: dict[str, int] = {}
        for r in self.results:
            for s in r["scorers"]:
                counts[s["player"]] = counts.get(s["player"], 0) + 1
        return max(sorted(counts.items()), key=lambda kv: kv[1])

    def player_goals(self, player: str) -> int:
        return sum(
            1 for r in self.results for s in r["scorers"] if s["player"].lower() == player.lower()
        )

    def club_wins(self, club: str) -> int:
        code = self.club_code(club)
        if code is None:
            return 0
        wins = 0
        for r in self.results:
            if r["home"] == code and r["home_goals"] > r["away_goals"]:
                wins += 1
            if r["away"] == code and r["away_goals"] > r["home_goals"]:
                wins += 1
        return wins

    def next_fixture(self, club: str) -> dict | None:
        code = self.club_code(club)
        if code is None:
            return None
        for f in sorted(self.fixtures, key=lambda x: x["date"]):
            if code in (f["home"], f["away"]):
                return {
                    "match_id": f["match_id"],
                    "date": f["date"],
                    "home": self.club_name(f["home"]),
                    "away": self.club_name(f["away"]),
                    "venue": f["venue"],
                }
        return None
