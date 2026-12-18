import pytest
import config

@pytest.mark.parametrize("raw", ["true", "TRUE", "1", "yes", "On", " on ", "Yes"])
def test_true(monkeypatch, raw):
    monkeypatch.setenv("X", raw)
    assert config.get_bool("X", default=False) is True

@pytest.mark.parametrize("raw", ["false", "False", "0", "no", "OFF", " off\n"])
def test_false(monkeypatch, raw):
    monkeypatch.setenv("X", raw)
    assert config.get_bool("X", default=True) is False

def test_unset_and_empty_default(monkeypatch):
    monkeypatch.delenv("X", raising=False)
    assert config.get_bool("X", True) is True
    assert config.get_bool("X") is False
    monkeypatch.setenv("X", "")
    assert config.get_bool("X", True) is True
    monkeypatch.setenv("X", "   ")
    assert config.get_bool("X", True) is True

@pytest.mark.parametrize("raw", ["maybe", "2", "truee", "nope"])
def test_invalid(monkeypatch, raw):
    monkeypatch.setenv("X", raw)
    with pytest.raises(ValueError):
        config.get_bool("X")

def test_get_int_unchanged(monkeypatch):
    monkeypatch.setenv("N", "42")
    assert config.get_int("N") == 42
    monkeypatch.delenv("N")
    assert config.get_int("N", 7) == 7
