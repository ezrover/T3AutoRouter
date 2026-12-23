import pytest
from scores import Leaderboard
from ops import run_script
from report import standings


def make():
    lb = Leaderboard()
    for p, s in [("bob", 50), ("amy", 70), ("cy", 50), ("di", 10)]:
        lb.set_score(p, s)
    return lb


def test_rank_ties():
    lb = make()
    assert [lb.rank(p) for p in ("amy", "bob", "cy", "di")] == [1, 2, 2, 4]


def test_top_and_count():
    lb = make()
    assert lb.top(3) == [("amy", 70), ("bob", 50), ("cy", 50)]
    assert lb.count_between(10, 50) == 3 and lb.count_between(5, 1) == 0


def test_update_remove():
    lb = make()
    lb.set_score("di", 99)
    assert lb.rank("di") == 1
    lb.remove("di")
    with pytest.raises(KeyError):
        lb.rank("di")


def test_script_and_report():
    lb = Leaderboard()
    r = run_script(lb, ["SET a 5", "SET b 7", "", "RANK a", "TOP 1", "COUNT 5 6"])
    assert r == [2, [("b", 7)], 1]
    assert standings(lb, 2) == ["1. b 7", "2. a 5"]
