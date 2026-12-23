from plan import plan

M = {
    "app": {"deps": ["lib", "util"]},
    "lib": {"deps": ["core"]},
    "util": {"deps": ["core"]},
    "core": {},
}


def test_levels():
    assert plan(M) == [["core"], ["lib", "util"], ["app"]]


def test_targets():
    assert plan(M, ["lib"]) == [["core"], ["lib"]]
