import copy, json
import pytest
from migrate import migrate, migrate_file

def v1(users, **extra):
    d = {"version": 1, "users": users}
    d.update(extra)
    return d

def test_full_example():
    doc = v1([
        {"name": "Ada  Augusta King", "email": " ADA@Example.COM ", "tags": "math, poet ,math,,x", "created": "12/10/1815"},
        {"name": "Plato", "email": "p@example.com", "tags": "", "created": "02/30/2020"},
        {"name": "  ", "email": "", "created": ""},
        {"email": None, "name": "Bo Peep", "tags": None, "created": "01/02/2021"},
        {"name": "Dup Licate", "email": "ada@example.com", "tags": "z", "created": "01/01/2000"},
        {"name": "Last One", "email": "L@example.com", "tags": "a", "created": "07/04/2021"},
    ], owner="team-x", meta={"a": [1, 2]})
    out = migrate(doc)
    assert out["version"] == 2
    assert out["owner"] == "team-x" and out["meta"] == {"a": [1, 2]}
    assert out["users"] == [
        {"id": 1, "first_name": "Ada Augusta", "last_name": "King", "email": "ada@example.com",
         "tags": ["math", "poet", "x"], "created": "1815-12-10"},
        {"id": 2, "first_name": "Plato", "last_name": "", "email": "p@example.com", "tags": [], "created": None},
        {"id": 3, "first_name": "", "last_name": "", "email": "", "tags": [], "created": None},
        {"id": 4, "first_name": "Bo", "last_name": "Peep", "email": "", "tags": [], "created": "2021-01-02"},
        {"id": 5, "first_name": "Last", "last_name": "One", "email": "l@example.com", "tags": ["a"], "created": "2021-07-04"},
    ]
    for u in out["users"]:
        assert list(u) == ["id", "first_name", "last_name", "email", "tags", "created"]

def test_blank_emails_not_deduped():
    out = migrate(v1([{"name": "A", "email": ""}, {"name": "B", "email": "  "}, {"name": "C"}]))
    assert [u["id"] for u in out["users"]] == [1, 2, 3]

def test_input_not_mutated():
    doc = v1([{"name": "A B", "email": "X@y.z", "tags": "a,b", "created": "01/02/2003"}], extra={"k": [1]})
    snap = copy.deepcopy(doc)
    migrate(doc)
    assert doc == snap

def test_v2_passthrough_is_copy():
    doc = {"version": 2, "users": [{"id": 1, "first_name": "A", "last_name": "B", "email": "e", "tags": ["x"], "created": None}], "z": {"q": 1}}
    out = migrate(doc)
    assert out == doc and out is not doc
    out["users"][0]["tags"].append("y")
    out["z"]["q"] = 2
    assert doc["users"][0]["tags"] == ["x"] and doc["z"]["q"] == 1

def test_idempotent():
    once = migrate(v1([{"name": "A B", "email": "a@b.c", "tags": "t", "created": "03/04/2021"}]))
    assert migrate(once) == once

@pytest.mark.parametrize("doc", [{"users": []}, {"version": 3, "users": []}, {"version": "1", "users": []}, {"version": None}])
def test_bad_version(doc):
    with pytest.raises(ValueError):
        migrate(doc)

def test_leap_day():
    out = migrate(v1([{"name": "A", "created": "02/29/2024"}, {"name": "B", "created": "02/29/2023"}]))
    assert [u["created"] for u in out["users"]] == ["2024-02-29", None]

def test_migrate_file_ok(tmp_path):
    src, dst = tmp_path / "in.json", tmp_path / "out.json"
    src.write_text(json.dumps(v1([{"name": "A B", "email": "a@b.c", "tags": "x", "created": "03/04/2021"},
                                 {"name": "C D", "email": "A@B.C"}])))
    assert migrate_file(str(src), str(dst)) == 1
    got = json.loads(dst.read_text())
    assert got["version"] == 2 and got["users"][0]["created"] == "2021-03-04" and len(got["users"]) == 1

def test_migrate_file_failure_leaves_dst_alone(tmp_path):
    dst = tmp_path / "out.json"
    for content in ['{"version": 7, "users": []}', "not json", '{"users": []}']:
        src = tmp_path / "in.json"
        src.write_text(content)
        with pytest.raises(Exception):
            migrate_file(str(src), str(dst))
        assert not dst.exists()
    dst.write_text("PRECIOUS")
    with pytest.raises(Exception):
        migrate_file(str(src), str(dst))
    assert dst.read_text() == "PRECIOUS"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []

def test_migrate_file_missing_src(tmp_path):
    dst = tmp_path / "out.json"
    with pytest.raises(Exception):
        migrate_file(str(tmp_path / "nope.json"), str(dst))
    assert not dst.exists()
