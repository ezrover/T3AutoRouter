from editor import Editor
from macro import Macro
from document import Document


def snap(e):
    return (e.text, e.cursor, e.selection)


def test_undo_empty():
    e = Editor("a")
    assert e.undo() is False and e.redo() is False


def test_typing_merges_and_restores_state():
    e = Editor("ab")
    e.move_to(1)
    start = snap(e)
    for c in "xyz":
        e.type(c)
    assert e.text == "axyzb"
    assert e.undo() is True
    assert snap(e) == start
    assert e.undo() is False
    assert e.redo() is True
    assert snap(e) == ("axyzb", 4, None)
    assert e.redo() is False


def test_backspace_merges_and_switch_splits():
    e = Editor("abcdef")
    e.backspace(); e.backspace()
    e.type("Z")
    assert e.text == "abcdZ"
    e.undo()
    assert snap(e) == ("abcd", 4, None)
    e.undo()
    assert snap(e) == ("abcdef", 6, None)


def test_newline_is_own_step_and_ends_run():
    e = Editor()
    e.type("a"); e.type("b")
    e.type("\n")
    e.type("c"); e.type("d")
    assert e.text == "ab\ncd"
    e.undo(); assert e.text == "ab\n"
    e.undo(); assert e.text == "ab"
    e.undo(); assert e.text == ""


def test_move_breaks_run_and_cursor_gap_breaks_run():
    e = Editor()
    e.type("a")
    e.move_to(0)
    e.move_to(1)
    e.type("b")
    assert e.text == "ab"
    e.undo(); assert e.text == "a"
    e.undo(); assert e.text == ""


def test_selection_replace_restores_selection():
    e = Editor("hello world")
    e.select(0, 5)
    before = snap(e)
    e.type("hi")
    e.type("!")  # does not merge into the selection replacement
    assert e.text == "hi! world"
    e.undo(); assert e.text == "hi world"
    e.undo(); assert snap(e) == before
    e.redo(); assert e.text == "hi world"


def test_noops_record_nothing_and_keep_run():
    e = Editor()
    e.backspace()
    e.type("")
    assert e.undo() is False
    e.type("a")
    e.type("")
    e.type("b")
    e.replace_all("zz", "y")
    e.type("c")
    e.undo()
    assert e.text == ""


def test_undo_ends_run():
    e = Editor()
    e.type("a"); e.undo(); e.redo()
    e.type("b")
    e.undo()
    assert e.text == "a"


def test_new_edit_clears_redo():
    e = Editor()
    e.type("a\n")
    e.undo()
    e.type("q")
    assert e.redo() is False


def test_replace_all_step():
    e = Editor("aXbXc")
    e.move_to(5)
    e.replace_all("X", "--")
    assert e.text == "a--b--c" and e.cursor == 5
    e.undo()
    assert snap(e) == ("aXbXc", 5, None)
    e.redo()
    assert e.text == "a--b--c"


def test_group_nested_and_empty():
    e = Editor()
    with e.group():
        e.type("a")
        e.move_to(0)
        e.type("b")
        with e.group():
            e.type("c\n")
        e.backspace()
    assert snap(e) == ("bca", 2, None)
    assert e.undo() is True
    assert snap(e) == ("", 0, None)
    assert e.undo() is False
    e.redo()
    assert snap(e) == ("bca", 2, None)
    e2 = Editor()
    with e2.group():
        pass
    assert e2.undo() is False


def test_group_ends_runs_around_it():
    e = Editor()
    e.type("a")
    with e.group():
        e.type("b")
    e.type("c")
    e.undo(); assert e.text == "ab"
    e.undo(); assert e.text == "a"
    e.undo(); assert e.text == ""


def test_history_limit_100():
    e = Editor()
    for i in range(150):
        e.type("x\n")
    n = 0
    while e.undo():
        n += 1
    assert n == 100
    assert e.text == "x\n" * 50


def test_macro_single_step():
    e = Editor("..")
    e.type("!")
    m = Macro().type("ab").move_to(0).type("Q\n").backspace()
    m.play(e)
    assert snap(e) == ("Q..!ab", 1, None)
    after = snap(e)
    e.undo()
    assert snap(e) == ("..!", 3, None)
    e.redo()
    assert snap(e) == after


def test_document_dirty_follows_text():
    d = Document("x")
    assert not d.dirty
    d.type("y")
    assert d.dirty
    d.save()
    assert not d.dirty
    d.editor.move_to(2)
    d.type("z")
    assert d.dirty
    d.editor.undo()
    assert not d.dirty
    d.editor.undo()
    assert d.dirty
    d.editor.redo()
    assert not d.dirty
