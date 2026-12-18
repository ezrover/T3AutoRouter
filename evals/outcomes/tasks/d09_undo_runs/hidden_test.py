from editor import Editor


def test_undo_restores_cursor_before_run():
    e = Editor("ab")
    e.move(1)
    e.type("x")
    e.type("yz")
    assert (e.text, e.cursor) == ("axyzb", 4)
    assert e.undo()
    assert (e.text, e.cursor) == ("ab", 1)
    assert e.redo()
    assert (e.text, e.cursor) == ("axyzb", 4)


def test_backspace_run_cursor_roundtrip():
    e = Editor("hello")
    e.backspace()
    e.backspace(2)
    assert (e.text, e.cursor) == ("he", 2)
    e.undo()
    assert (e.text, e.cursor) == ("hello", 5)
    e.redo()
    assert (e.text, e.cursor) == ("he", 2)


def test_type_after_undo_starts_new_step_and_clears_redo():
    e = Editor()
    e.type("ab")
    assert e.undo()
    e.type("c")
    assert e.text == "c"
    assert e.redo() is False
    assert e.text == "c"
    assert e.undo() and e.text == ""
    assert e.redo() and e.text == "c"


def test_typing_after_undo_does_not_merge_into_redoable_step():
    e = Editor()
    e.type("one")
    e.move(3)
    e.type("two")
    assert e.undo() and e.text == "one"
    e.type("X")
    assert e.text == "oneX"
    assert e.undo() and e.text == "one"
    assert e.redo() and e.text == "oneX"
    assert e.undo() and e.undo() and e.text == ""


def test_redo_then_type_does_not_merge_with_redone_step():
    e = Editor()
    e.type("ab")
    e.undo()
    e.redo()
    e.type("c")
    assert e.text == "abc"
    e.undo()
    assert e.text == "ab"
    e.undo()
    assert e.text == ""


def test_undo_stack_order_with_mixed_runs():
    e = Editor()
    e.type("abc")
    e.backspace()
    e.type("d")
    e.mark()
    e.type("e")
    assert e.text == "abde"
    e.undo(); assert e.text == "abd"
    e.undo(); assert e.text == "ab"
    e.undo(); assert e.text == "abc"
    e.undo(); assert e.text == ""
    assert e.undo() is False


def test_type_then_backspace_are_separate_steps():
    e = Editor()
    e.type("abc")
    e.backspace(2)
    e.undo()
    assert e.text == "abc"
    e.undo()
    assert e.text == ""


def test_non_adjacent_typing_not_merged_even_without_move_call():
    e = Editor("xy")
    e.type("a")            # cursor was 2 -> 'xya'
    e.buf.set_cursor(0)    # cursor jump bypassing Editor.move
    e.type("b")
    assert e.text == "bxya"
    e.undo()
    assert e.text == "xya"


def test_limit_keeps_exactly_limit_steps():
    e = Editor(limit=3)
    for ch in "abcde":
        e.type(ch)
        e.mark()
    n = 0
    while e.undo():
        n += 1
    assert n == 3 and e.text == "ab"


def test_backspace_at_start_records_nothing():
    e = Editor()
    e.backspace()
    assert e.undo() is False
    e.type("a")
    e.move(0)
    e.backspace(5)
    assert e.undo() is True and e.text == ""
    assert e.undo() is False


def test_backspace_more_than_available_clamped_and_undone_fully():
    e = Editor("abc")
    e.move(2)
    e.backspace(10)
    assert (e.text, e.cursor) == ("c", 0)
    e.undo()
    assert (e.text, e.cursor) == ("abc", 2)


def test_redo_after_multiple_undos_replays_in_order():
    e = Editor()
    e.type("a"); e.mark()
    e.type("b"); e.mark()
    e.type("c")
    e.undo(); e.undo(); e.undo()
    assert e.text == ""
    e.redo(); assert e.text == "a"
    e.redo(); assert e.text == "ab"
    e.redo(); assert e.text == "abc"
    assert e.redo() is False


def test_undo_ends_run_for_backspace_too():
    e = Editor("abcd")
    e.backspace()
    e.undo()
    e.backspace()
    assert e.text == "abc"
    e.undo()
    assert e.text == "abcd"
    assert e.redo() and e.text == "abc"
