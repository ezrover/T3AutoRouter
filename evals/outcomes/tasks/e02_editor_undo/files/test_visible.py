from editor import Editor
from macro import Macro
from document import Document


def test_type_backspace():
    e = Editor("ab")
    e.type("cd")
    e.backspace()
    assert e.text == "abc" and e.cursor == 3


def test_selection_replace():
    e = Editor("hello world")
    e.select(0, 5)
    e.type("bye")
    assert e.text == "bye world" and e.selection is None


def test_macro():
    e = Editor()
    Macro().type("ab").backspace().type("c").play(e)
    assert e.text == "ac"


def test_document_dirty():
    d = Document("x")
    d.type("y")
    assert d.dirty
    d.save()
    assert not d.dirty
