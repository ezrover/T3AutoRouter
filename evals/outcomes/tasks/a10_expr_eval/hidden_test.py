import pytest
from calc import evaluate, CalcError

@pytest.mark.parametrize("expr,expected", [
    ("1+2*3", 7), ("(1+2)*3", 9), ("10-4-3", 3), ("2*3%4", 2),
    ("2^3^2", 512), ("-2^2", -4), ("2^-1", 0.5), ("2^-2^2", 2 ** -(2 ** 2)),
    ("--3", 3), ("3 - -3", 6), ("+4", 4), ("-(2+3)", -5),
    ("7//2", 3), ("-7//2", -4), ("-7%3", 2), ("7%-3", -2), ("7.5//2", 3.0),
    ("6/3", 2.0), ("7/2", 3.5), ("1/4+.25", 0.5), ("7.", 7.0), (".5*4", 2.0),
    ("min(3,1,2)", 1), ("max(1)", 1), ("max(1, 2+3, 4)", 5), ("abs(-3)", 3), ("abs(-2.5)", 2.5),
    ("sqrt(16)", 4.0), ("min(max(1,2),abs(-5))", 2), ("2*max(1,3)^2", 18),
    ("  1 +\t2 ", 3), ("100", 100), ("2^10", 1024), ("(2)", 2), ("((3))*2", 6),
    ("-2*-3", 6), ("2*-3", -6), ("1-2-3", -4), ("8/2/2", 2.0), ("2^0.5*2^0.5", 2.0000000000000004),
    ("10 % 4 * 3", 6), ("1 + 2 - 3 + 4", 4), ("-3^2", -9), ("(-3)^2", 9), ("2^3*2", 16),
])
def test_values(expr, expected):
    r = evaluate(expr)
    assert r == expected

def test_types():
    assert type(evaluate("6/3")) is float
    assert type(evaluate("7//2")) is int
    assert type(evaluate("2^3")) is int
    assert type(evaluate("2.0+1")) is float
    assert type(evaluate("sqrt(4)")) is float
    assert type(evaluate("max(1,2)")) is int
    assert type(evaluate("5")) is int

def test_variables():
    assert evaluate("x*2+y", {"x": 3, "y": 0.5}) == 6.5
    assert evaluate("max(a, b)", {"a": 1, "b": 9}) == 9
    assert evaluate("_v1 + V", {"_v1": 1, "V": 2}) == 3

@pytest.mark.parametrize("expr", [
    "", "   ", "1+", "+", "*2", "2*", "(1", "1)", "()", "(1+2", "1 2", "2 3 4",
    "1..2", "1.2.3", "2(3)", "(1)(2)", "3x", "x", "foo(1)", "max()", "max(1,)", "max(,1)",
    "abs(1,2)", "abs()", "sqrt(1,2)", "sqrt(-1)", "max", "min + 1", "1/0", "1//0", "1%0", "5 % 0.0",
    "0^-1", "(-8)^0.5", "1 $ 2", "1 ** 2", "2^^2", "1,2", "max(1 2)", "x(1)", "10^1000.5", "1e5",
])
def test_errors(expr):
    with pytest.raises(CalcError):
        evaluate(expr, {"y": 1})

def test_calcerror_is_valueerror():
    assert issubclass(CalcError, ValueError)

def test_variable_cannot_be_called_and_function_names_are_case_sensitive():
    with pytest.raises(CalcError):
        evaluate("x(2)", {"x": 3})
    with pytest.raises(CalcError):
        evaluate("MAX(1,2)")
    with pytest.raises(CalcError):
        evaluate("a+1", {"A": 1})

def test_variables_default_not_shared():
    with pytest.raises(CalcError):
        evaluate("q", None)

def test_big_ints():
    assert evaluate("2^100") == 2 ** 100
    assert evaluate("10^20//3") == 10 ** 20 // 3
