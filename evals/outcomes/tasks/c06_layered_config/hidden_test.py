from settings import load_config

def write(p, text):
    p.write_text(text)
    return str(p)

def test_coercion_and_lowercase(tmp_path):
    f = write(tmp_path / "a.ini", "[Server]\nHost = example.com \nPort=8080\nDebug = TRUE\nRatio=0.75\nQuiet=false\nName=007x\nNeg=-3\n")
    cfg = load_config([f], env={})
    assert cfg == {"server": {"host": "example.com", "port": 8080, "debug": True,
                              "ratio": 0.75, "quiet": False, "name": "007x", "neg": -3}}
    assert type(cfg["server"]["port"]) is int
    assert type(cfg["server"]["ratio"]) is float

def test_layering_key_by_key(tmp_path):
    a = write(tmp_path / "a.ini", "[db]\nhost=a\nport=1\n[x]\ny=1\n")
    b = write(tmp_path / "b.ini", "[db]\nport=2\n[new]\nk=v\n")
    cfg = load_config([a, str(tmp_path / "missing.ini"), b], env={})
    assert cfg == {"db": {"host": "a", "port": 2}, "x": {"y": 1}, "new": {"k": "v"}}

def test_env_overrides(tmp_path):
    a = write(tmp_path / "a.ini", "[db]\nhost=a\nport=1\n")
    env = {"APP_DB__PORT": "5432", "APP_DB__SSL": "True", "APP_CACHE__TTL": "1.5",
           "APP_NOUNDERSCORE": "zzz", "OTHER_DB__HOST": "bad", "HOME": "/x"}
    cfg = load_config([a], env=env)
    assert cfg == {"db": {"host": "a", "port": 5432, "ssl": True},
                   "cache": {"ttl": 1.5}}

def test_custom_prefix_and_key_with_underscores(tmp_path):
    env = {"MY_APP__LOG_LEVEL": " debug ", "APP_APP__X": "1"}
    cfg = load_config([], env=env, prefix="MY_")
    assert cfg == {"app": {"log_level": "debug"}}

def test_default_env_is_os_environ(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_Z__K", "9")
    assert load_config([]).get("z") == {"k": 9}

def test_empty(tmp_path):
    assert load_config([], env={}) == {}
