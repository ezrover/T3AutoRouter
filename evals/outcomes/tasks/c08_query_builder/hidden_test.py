import sqlite3
import pytest
from querybuilder import build_select, build_count

@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER, email TEXT, team TEXT)")
    c.executemany("INSERT INTO users VALUES (?,?,?,?,?)", [
        (1, "ann", 30, "ann@example.com", "red"),
        (2, "bob", 25, None, "red"),
        (3, "cy", 41, "cy@example.com", "blue"),
        (4, "dee", 25, None, "green"),
        (5, "o'neil", 52, "on@example.com", None),
    ])
    return c

def run(c, q):
    sql, params = q
    return c.execute(sql, params).fetchall()

def ids(c, **kw):
    kw.setdefault("columns", ["id"])
    kw.setdefault("order_by", "id")
    return [r[0] for r in run(c, build_select("users", **kw))]

def test_basic_and_columns(conn):
    assert run(conn, build_select("users", ["name"], {"id": 3})) == [("cy",)]
    assert len(run(conn, build_select("users"))) == 5
    assert len(run(conn, build_select("users"))[0]) == 5

def test_operators(conn):
    assert ids(conn, filters={"age__gt": 30}) == [3, 5]
    assert ids(conn, filters={"age__gte": 30}) == [1, 3, 5]
    assert ids(conn, filters={"age__lt": 30}) == [2, 4]
    assert ids(conn, filters={"age__lte": 25}) == [2, 4]
    assert ids(conn, filters={"team__ne": "red"}) == [3, 4]   # NULL team excluded by SQL semantics
    assert ids(conn, filters={"name__like": "%e%"}) == [4, 5]
    assert ids(conn, filters={"age__eq": 25, "team": "red"}) == [2]

def test_null_handling(conn):
    assert ids(conn, filters={"email": None}) == [2, 4]
    assert ids(conn, filters={"email__ne": None}) == [1, 3, 5]
    assert ids(conn, filters={"team__eq": None}) == [5]

def test_collections(conn):
    assert ids(conn, filters={"id": [1, 3, 9]}) == [1, 3]
    assert ids(conn, filters={"id": (2,)}) == [2]
    assert ids(conn, filters={"id": {4, 5}}) == [4, 5]
    assert ids(conn, filters={"id__ne": [1, 2]}) == [3, 4, 5]
    assert ids(conn, filters={"id": []}) == []
    assert ids(conn, filters={"id__ne": []}) == [1, 2, 3, 4, 5]
    assert ids(conn, filters={"id__ne": [], "age": 25}) == [2, 4]

def test_bad_operator_combos(conn):
    for f in ({"age__gt": None}, {"age__like": None}, {"age__gt": [1, 2]}, {"age__lt": []}, {"name__like": (1,)}):
        with pytest.raises(ValueError):
            build_select("users", filters=f)

def test_unknown_suffix_is_part_of_column(conn):
    conn.execute("ALTER TABLE users ADD COLUMN created__at TEXT")
    conn.execute("UPDATE users SET created__at='t' WHERE id=1")
    assert ids(conn, filters={"created__at": "t"}) == [1]

def test_order_and_limit(conn):
    assert ids(conn, order_by="-age")[:3] == [5, 3, 1]
    assert ids(conn, order_by=["age", "-id"]) == [4, 2, 1, 3, 5]
    assert ids(conn, order_by="id", limit=2) == [1, 2]
    assert ids(conn, order_by="id", limit=0) == []

def test_count(conn):
    assert run(conn, build_count("users")) == [(5,)]
    assert run(conn, build_count("users", {"age": 25})) == [(2,)]
    assert run(conn, build_count("users", {"id": [], })) == [(0,)]
    assert run(conn, build_count("users", {"email": None, "team": "red"})) == [(1,)]

VALUE_ATTACKS = ["x' OR '1'='1", "'; DROP TABLE users; --", "\" OR \"\"=\"", "1 OR 1=1", "o'neil"]

@pytest.mark.parametrize("v", VALUE_ATTACKS)
def test_value_attacks_are_data(conn, v):
    q = build_select("users", filters={"name": v})
    assert v not in q[0]
    assert q[1] and list(q[1]) == [v]
    rows = run(conn, q)
    assert rows == ([(5, "o'neil", 52, "on@example.com", None)] if v == "o'neil" else [])
    assert run(conn, build_count("users", {"name": v})) == [(len(rows),)]
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone() == (5,)
    q = build_select("users", filters={"name__like": v})
    assert v not in q[0]
    q = build_select("users", filters={"name": [v, "zzz"]})
    assert v not in q[0]
    run(conn, q)

@pytest.mark.parametrize("bad", [
    "users; DROP TABLE users", "users --", "1users", "user s", "", "users WHERE 1=1",
    'users"', "main.users", None, 5,
])
def test_bad_table(bad):
    with pytest.raises(ValueError):
        build_select(bad)
    with pytest.raises(ValueError):
        build_count(bad)

@pytest.mark.parametrize("bad", [
    "id, (SELECT sql FROM sqlite_master)", "name; DROP TABLE users", "*", "id)", "", "a b", "na-me", None,
])
def test_bad_column(bad):
    with pytest.raises(ValueError):
        build_select("users", columns=[bad])
    with pytest.raises(ValueError):
        build_select("users", filters={bad: 1})
    with pytest.raises(ValueError):
        build_select("users", filters={bad if bad is not None else 5: 1})
    with pytest.raises(ValueError):
        build_count("users", {bad: 1})
    with pytest.raises(ValueError):
        build_select("users", columns=["id", bad])

def test_empty_columns():
    with pytest.raises(ValueError):
        build_select("users", columns=[])

@pytest.mark.parametrize("bad", [
    "name; DROP TABLE users", "name DESC", "-", "--name", "1", "name, id", "(SELECT 1)", "-name; --", ["id", "x y"], [""],
])
def test_bad_order(bad):
    with pytest.raises(ValueError):
        build_select("users", order_by=bad)

@pytest.mark.parametrize("bad", ["1; DROP TABLE users", "5", -1, 1.5, True, False, [1], "1 OFFSET 2"])
def test_bad_limit(bad):
    with pytest.raises(ValueError):
        build_select("users", limit=bad)

def test_filter_keys_with_operator_injection():
    for k in ["name__eq; DROP TABLE users", "name__gt OR 1=1", "x__like'--"]:
        with pytest.raises(ValueError):
            build_select("users", filters={k: 1})
