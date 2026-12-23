import pytest
from cache import Cache
from store import UserStore
from service import UserService

@pytest.fixture
def env():
    st = UserStore()
    st.insert(1, "ann", "red")
    st.insert(2, "bob", "red")
    st.insert(3, "cy", "blue")
    return st, UserService(st, Cache())

def names(users):
    return [u["name"] for u in users]

def test_cached_reads_hit_store_once(env):
    st, svc = env
    svc.get_user(1); svc.get_user(1); svc.get_user(1)
    assert st.reads == 1
    svc.list_team("red"); svc.list_team("red")
    assert st.reads == 2

def test_move_team_updates_both_lists(env):
    st, svc = env
    assert names(svc.list_team("red")) == ["ann", "bob"]
    assert names(svc.list_team("blue")) == ["cy"]
    svc.update_user(1, team="blue")
    assert names(svc.list_team("red")) == ["bob"]
    assert names(svc.list_team("blue")) == ["ann", "cy"]
    assert svc.get_user(1)["team"] == "blue"

def test_rename_visible_in_team_list(env):
    st, svc = env
    svc.list_team("red")
    svc.update_user(2, name="robert")
    assert names(svc.list_team("red")) == ["ann", "robert"]
    assert svc.get_user(2)["name"] == "robert"

def test_delete_removes_everywhere(env):
    st, svc = env
    svc.get_user(2)
    svc.list_team("red")
    svc.delete_user(2)
    assert svc.get_user(2) is None
    assert names(svc.list_team("red")) == ["ann"]

def test_unrelated_entries_stay_cached(env):
    st, svc = env
    svc.list_team("blue"); svc.get_user(3)
    before = st.reads
    svc.update_user(1, team="green")
    svc.list_team("blue"); svc.get_user(3)
    # only the lookups made by update_user itself may add reads; blue/user 3 must not be refetched
    assert st.reads - before <= 1

def test_update_to_new_empty_team(env):
    st, svc = env
    assert svc.list_team("green") == []
    svc.update_user(3, team="green")
    assert names(svc.list_team("green")) == ["cy"]
    assert svc.list_team("blue") == []
