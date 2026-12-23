import pytest
from minisql import query, SQLError

T = {
    "emp": [
        {"id": 1, "name": "Ann", "dept": "eng", "salary": 100, "boss": None},
        {"id": 2, "name": "Bob", "dept": "eng", "salary": 80, "boss": 1},
        {"id": 3, "name": "Cid", "dept": "ops", "salary": 70, "boss": 1},
        {"id": 4, "name": "Dee", "dept": "ops", "salary": None, "boss": 3},
        {"id": 5, "name": "Eve", "dept": None, "salary": 90, "boss": 1},
        {"id": 6, "name": "O'Neil", "dept": "eng", "salary": 80, "boss": 2},
    ],
    "empty": [],
}

def q(s):
    return query(s, T)

def test_star_and_where():
    r = q("select * from emp where id = 2")
    assert r == [{"id": 2, "name": "Bob", "dept": "eng", "salary": 80, "boss": 1}]

def test_projection_alias_and_names():
    r = q("SELECT name, salary * 2 AS dbl, salary + 1 FROM emp WHERE id <= 2")
    assert r == [{"name": "Ann", "dbl": 200, "salary + 1": 101}, {"name": "Bob", "dbl": 160, "salary + 1": 81}]

def test_null_logic_where():
    assert [x["id"] for x in q("SELECT id FROM emp WHERE salary > 75")] == [1, 2, 5, 6]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE NOT salary > 75")] == [3]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE salary IS NULL")] == [4]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE dept IS NOT NULL AND boss IS NULL")] == [1]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE salary > 85 OR dept = 'ops'")] == [1, 3, 4, 5]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE dept = 'eng' OR dept <> 'eng'")] == [1, 2, 3, 4, 6]

def test_in_between_like():
    assert [x["id"] for x in q("SELECT id FROM emp WHERE id IN (1, 3, 99)")] == [1, 3]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE id NOT IN (1, 2, 3)")] == [4, 5, 6]
    assert q("SELECT id FROM emp WHERE id NOT IN (1, NULL)") == []
    assert [x["id"] for x in q("SELECT id FROM emp WHERE id IN (2, NULL)")] == [2]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE salary BETWEEN 80 AND 90")] == [2, 5, 6]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE salary NOT BETWEEN 80 AND 90")] == [1, 3]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE name LIKE '_o%'")] == [2]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE name LIKE 'o%'")] == []
    assert [x["id"] for x in q("SELECT id FROM emp WHERE name NOT LIKE '%e%'")] == [1, 2, 3]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE name = 'O''Neil'")] == [6]

def test_precedence():
    assert q("SELECT 1 + 2 * 3 AS v FROM emp LIMIT 1") == [{"v": 7}]
    assert q("SELECT (1 + 2) * 3 AS v FROM emp LIMIT 1") == [{"v": 9}]
    assert q("SELECT -2 * 3 - -1 AS v FROM emp LIMIT 1") == [{"v": -5}]
    assert q("SELECT 7 / 2 AS v FROM emp LIMIT 1") == [{"v": 3.5}]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE id = 1 OR id = 2 AND id = 3")] == [1]
    assert [x["id"] for x in q("SELECT id FROM emp WHERE NOT id = 1 AND id < 3")] == [2]

def test_order_limit_offset():
    assert [x["id"] for x in q("SELECT id FROM emp ORDER BY salary")] == [4, 3, 2, 6, 5, 1]
    assert [x["id"] for x in q("SELECT id FROM emp ORDER BY salary DESC")] == [1, 5, 2, 6, 3, 4]
    assert [x["id"] for x in q("SELECT id FROM emp ORDER BY dept ASC, salary DESC")] == [5, 1, 2, 6, 3, 4]
    assert [x["id"] for x in q("SELECT id FROM emp ORDER BY id DESC LIMIT 2 OFFSET 1")] == [5, 4]
    assert q("SELECT id FROM emp LIMIT 0") == []
    assert [x["id"] for x in q("SELECT id FROM emp ORDER BY id LIMIT 10 OFFSET 4")] == [5, 6]

def test_order_by_alias_and_expr():
    r = q("SELECT name, salary * -1 AS neg FROM emp WHERE salary IS NOT NULL ORDER BY neg LIMIT 2")
    assert [x["name"] for x in r] == ["Ann", "Eve"]
    r = q("SELECT id FROM emp WHERE salary IS NOT NULL ORDER BY salary + id DESC LIMIT 1")
    assert r == [{"id": 1}]

def test_distinct():
    r = q("SELECT DISTINCT dept FROM emp ORDER BY dept")
    assert r == [{"dept": None}, {"dept": "eng"}, {"dept": "ops"}]
    assert q("SELECT DISTINCT salary FROM emp WHERE salary = 80") == [{"salary": 80}]

def test_aggregates_no_group():
    r = q("SELECT COUNT(*), COUNT(salary), SUM(salary), AVG(salary), MIN(salary), MAX(name) FROM emp")
    assert r == [{"COUNT(*)": 6, "COUNT(salary)": 5, "SUM(salary)": 420, "AVG(salary)": 84.0,
                  "MIN(salary)": 70, "MAX(name)": "O'Neil"}]
    assert isinstance(r[0]["AVG(salary)"], float)

def test_aggregates_empty_table():
    r = query("SELECT COUNT(*) AS n, SUM(x) AS s, AVG(x) AS a, MIN(x) AS m FROM empty", T)
    assert r == [{"n": 0, "s": None, "a": None, "m": None}]
    assert q("SELECT COUNT(*) AS n FROM emp WHERE id > 100") == [{"n": 0}]
    assert q("SELECT SUM(salary) AS s FROM emp WHERE id > 100") == [{"s": None}]
    assert query("SELECT name FROM empty", T) == []
    assert query("SELECT * FROM empty", T) == []

def test_group_by_order_of_first_occurrence():
    r = q("SELECT dept, COUNT(*) AS n, SUM(salary) AS tot FROM emp GROUP BY dept")
    assert r == [{"dept": "eng", "n": 3, "tot": 260}, {"dept": "ops", "n": 2, "tot": 70},
                 {"dept": None, "n": 1, "tot": 90}]

def test_having_and_order_by_aggregate():
    r = q("SELECT dept, COUNT(*) AS n FROM emp GROUP BY dept HAVING COUNT(*) >= 2 ORDER BY COUNT(*) DESC")
    assert r == [{"dept": "eng", "n": 3}, {"dept": "ops", "n": 2}]
    r = q("SELECT dept FROM emp GROUP BY dept HAVING SUM(salary) > 80 ORDER BY SUM(salary)")
    assert r == [{"dept": None}, {"dept": "eng"}]
    r = q("SELECT dept, AVG(salary) AS a FROM emp GROUP BY dept ORDER BY a DESC")
    assert [x["dept"] for x in r] == [None, "eng", "ops"]

def test_aggregate_expression():
    r = q("SELECT dept, MAX(salary) - MIN(salary) AS spread FROM emp WHERE dept = 'eng' GROUP BY dept")
    assert r == [{"dept": "eng", "spread": 20}]
    r = q("SELECT COUNT(boss) FROM emp")
    assert r == [{"COUNT(boss)": 5}]

def test_where_with_name_text_spacing():
    r = q("select   salary*2   from emp where id=1")
    assert r == [{"salary*2": 200}]

@pytest.mark.parametrize("bad", [
    "SELECT FROM emp",
    "SELECT id emp",
    "SELECT id FROM nope",
    "SELECT nope FROM emp",
    "SELECT id FROM emp WHERE nope = 1",
    "SELECT id FROM emp WHERE COUNT(*) > 1",
    "SELECT name, COUNT(*) FROM emp",
    "SELECT dept, name FROM emp GROUP BY dept",
    "SELECT id FROM emp WHERE id = 'a'",
    "SELECT 1 / 0 FROM emp",
    "SELECT id FROM emp WHERE id = ",
    "SELECT id FROM emp LIMIT x",
    "SELECT id FROM emp garbage",
    "SELECT 'abc FROM emp",
    "SELECT id FROM emp WHERE (id = 1",
    "SELECT id FROM emp GROUP BY COUNT(*)",
    "SELECT id FROM emp WHERE id @ 1",
])
def test_errors(bad):
    with pytest.raises(SQLError):
        q(bad)
