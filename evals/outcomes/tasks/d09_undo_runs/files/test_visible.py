from editor import Editor


def test_type_and_undo():
    e = Editor()
    e.type("ab")
    e.type("cd")
    assert e.text == "abcd"
    assert e.undo() and e.text == ""
    assert e.redo() and e.text == "abcd" and e.cursor == 4


def test_move_breaks_run():
    e = Editor()
    e.type("ab")
    e.move(0)
    e.type("X")
    assert e.text == "Xab"
    e.undo()
    assert e.text == "ab"


def test_backspace_run():
    e = Editor("hello")
    e.backspace()
    e.backspace()
    assert e.text == "hel"
    e.undo()
    assert e.text == "hello"
