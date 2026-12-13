from datasheet_agent.matchday.fixtures import FixtureStore

FX = FixtureStore()


def test_score_between_exact():
    assert FX.score_between("Harbor City FC", "Northgate United") == (
        "Harbor City FC 2, Northgate United 1"
    )


def test_top_scorer_unique():
    assert FX.top_scorer() == ("Jonas Reber", 4)


def test_attendance_and_goals():
    assert FX.attendance_between("Kingsbridge Athletic", "Westmere City") == 18940
    assert FX.total_goals_between("Kingsbridge Athletic", "Westmere City") == 5


def test_wins_and_player_goals():
    assert FX.club_wins("Harbor City FC") == 2
    assert FX.player_goals("Dario Venn") == 3


def test_next_fixture():
    f = FX.next_fixture("Harbor City FC")
    assert f["date"] == "2026-04-11"
    assert f["away"] == "Kingsbridge Athletic"


def test_unknown_pairing_is_none():
    assert FX.result_between("Harbor City FC", "Eastvale Rovers") is None
