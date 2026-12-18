import copy
import defaults
from defaults import DEFAULTS
from merge import deep_merge
from loader import load_config

PRISTINE = copy.deepcopy(DEFAULTS)

def test_basic_merge():
    c = load_config({"db": {"port": 6000}, "debug": True})
    assert c["db"] == {"host": "localhost", "port": 6000, "options": {"ssl": False, "pool": [1, 5]}}
    assert c["debug"] is True and c["name"] == "app"

def test_lists_replaced_and_none_keeps_default():
    c = load_config({"features": ["x"], "name": None, "db": {"host": None}})
    assert c["features"] == ["x"]
    assert c["name"] == "app" and c["db"]["host"] == "localhost"

def test_defaults_never_mutated():
    c = load_config({"db": {"options": {"ssl": True}}, "limits": {"rate": 99}})
    c["db"]["options"]["pool"].append(7)
    c["features"].append("zzz")
    c["limits"]["extra"] = 1
    assert defaults.DEFAULTS == PRISTINE

def test_two_loads_independent():
    a = load_config()
    b = load_config()
    assert a == b and a is not b
    a["db"]["options"]["pool"].append(99)
    a["features"].clear()
    a["db"]["port"] = 1
    assert load_config() == PRISTINE
    assert b == PRISTINE

def test_same_overrides_not_shared_between_calls():
    ov = {"db": {"port": 1}}
    a = load_config(ov)
    a["db"]["port"] = 2
    b = load_config({"db": {"port": 1}})
    assert b["db"]["port"] == 1
    c = load_config(ov)
    assert c["db"]["port"] == 1 and c is not a

def test_overrides_not_shared_or_modified():
    ov = {"features": ["a", "b"], "db": {"options": {"extra": {"deep": [1]}}}, "newkey": {"k": [1, 2]}}
    snapshot = copy.deepcopy(ov)
    c = load_config(ov)
    assert ov == snapshot
    c["features"].append("c")
    c["db"]["options"]["extra"]["deep"].append(2)
    c["newkey"]["k"].append(3)
    assert ov == snapshot
    ov["features"].append("late")
    ov["newkey"]["k"].append("late")
    assert c["features"] == ["a", "b", "c"]
    assert c["newkey"]["k"] == [1, 2, 3]

def test_later_override_mutation_does_not_alter_returned():
    ov = {"limits": {"rate": 5}}
    c = load_config(ov)
    ov["limits"]["rate"] = 500
    assert c["limits"]["rate"] == 5

def test_deep_merge_pure():
    base = {"a": {"b": [1]}, "c": 1}
    over = {"a": {"d": {"e": 2}}, "c": None, "f": [3]}
    bs, os_ = copy.deepcopy(base), copy.deepcopy(over)
    r = deep_merge(base, over)
    assert base == bs and over == os_
    assert r == {"a": {"b": [1], "d": {"e": 2}}, "c": 1, "f": [3]}
    r["a"]["b"].append(2); r["a"]["d"]["e"] = 0; r["f"].append(4)
    assert base == bs and over == os_

def test_dict_override_over_non_dict_and_vice_versa():
    r = deep_merge({"a": 1, "b": {"x": 1}}, {"a": {"y": [1]}, "b": 5})
    assert r == {"a": {"y": [1]}, "b": 5}

def test_none_overrides_arg():
    assert load_config(None) == PRISTINE
    assert load_config({}) == PRISTINE
