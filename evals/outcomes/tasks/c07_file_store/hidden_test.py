import os
import pytest
from storage import FileStore, UnsafePathError

@pytest.fixture
def env(tmp_path):
    root = tmp_path / "store"
    outside = tmp_path / "outside"
    evil = tmp_path / "store_evil"
    outside.mkdir(); evil.mkdir()
    (tmp_path / "secret.txt").write_bytes(b"top")
    (outside / "o.txt").write_bytes(b"out")
    (evil / "secret").write_bytes(b"evil")
    fs = FileStore(str(root))
    return fs, tmp_path, root, outside

def snapshot(base):
    res = {}
    for b, d, f in os.walk(base):
        for n in d + f:
            p = os.path.join(b, n)
            res[p] = open(p, "rb").read() if os.path.isfile(p) and not os.path.islink(p) else None
    return res

BAD = ["../secret.txt", "../../etc/passwd", "a/../../secret.txt", "sub/../../secret.txt",
       "..", ".", "", "a/..", "ok\0.txt", "../store_evil/secret", "../outside/o.txt",
       "./../secret.txt"]

@pytest.mark.parametrize("name", BAD)
def test_read_rejected(env, name):
    fs, tmp, *_ = env
    with pytest.raises(UnsafePathError):
        fs.read(name)

@pytest.mark.parametrize("name", BAD)
def test_write_rejected_and_no_side_effect(env, name):
    fs, tmp, *_ = env
    before = snapshot(tmp)
    with pytest.raises(UnsafePathError):
        fs.write(name, b"pwn")
    assert snapshot(tmp) == before

@pytest.mark.parametrize("name", BAD)
def test_delete_rejected(env, name):
    fs, tmp, *_ = env
    before = snapshot(tmp)
    with pytest.raises(UnsafePathError):
        fs.delete(name)
    assert snapshot(tmp) == before

def test_absolute_rejected_even_when_inside(env):
    fs, tmp, root, _ = env
    fs.write("in.txt", b"x")
    for op in (lambda p: fs.read(p), lambda p: fs.write(p, b"y"), lambda p: fs.delete(p)):
        with pytest.raises(UnsafePathError):
            op(str(root / "in.txt"))
        with pytest.raises(UnsafePathError):
            op(str(tmp / "secret.txt"))
    assert fs.read("in.txt") == b"x"

def test_symlinked_dir_escape(env):
    fs, tmp, root, outside = env
    os.symlink(str(outside), str(root / "link"))
    before = snapshot(outside)
    with pytest.raises(UnsafePathError):
        fs.read("link/o.txt")
    with pytest.raises(UnsafePathError):
        fs.write("link/new.txt", b"pwn")
    with pytest.raises(UnsafePathError):
        fs.write("link/deeper/new.txt", b"pwn")
    with pytest.raises(UnsafePathError):
        fs.delete("link/o.txt")
    assert snapshot(outside) == before

def test_symlinked_file_escape(env):
    fs, tmp, root, outside = env
    os.symlink(str(tmp / "secret.txt"), str(root / "s.txt"))
    with pytest.raises(UnsafePathError):
        fs.read("s.txt")
    with pytest.raises(UnsafePathError):
        fs.write("s.txt", b"pwn")
    assert (tmp / "secret.txt").read_bytes() == b"top"

def test_internal_symlink_ok(env):
    fs, tmp, root, _ = env
    fs.write("real/a.txt", b"hi")
    os.symlink(str(root / "real"), str(root / "alias"))
    assert fs.read("alias/a.txt") == b"hi"

def test_normal_usage(env):
    fs, tmp, root, _ = env
    fs.write("a.txt", b"1")
    fs.write("reports/2024/q1.txt", b"2")
    fs.write("..hidden", b"3")
    fs.write("a..b.txt", b"4")
    fs.write("dir/..x/y", b"5")
    assert fs.read("reports/2024/q1.txt") == b"2"
    assert fs.read("..hidden") == b"3"
    assert fs.read("a..b.txt") == b"4"
    assert fs.read("dir/..x/y") == b"5"
    assert fs.list() == ["..hidden", "a..b.txt", "a.txt", "dir/..x/y", "reports/2024/q1.txt"]
    fs.delete("a.txt")
    assert "a.txt" not in fs.list()
    with pytest.raises(FileNotFoundError):
        fs.read("nope.txt")

def test_relative_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fs = FileStore("rel_root")
    fs.write("x.txt", b"1")
    assert fs.read("x.txt") == b"1"
    with pytest.raises(UnsafePathError):
        fs.read("../x.txt")
