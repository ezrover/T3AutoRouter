import pytest
import calc
from calc import evaluate, CalcError
import tokenizer, parsing, evaluator

# ---- pre-existing behaviour ----
@pytest.mark.parametrize("expr,vars,expected", [
    ("1 + 2 * 3", None, 7),
    ("(1 + 2) * 3", None, 9),
    ("10 - 4 - 3", None, 3),
    ("100 / 10 / 5", None, 2),
    ("7 / 2", None, 3.5),
    ("-4 + x", {"x": 10}, 6),
    ("--3", None, 3),
    ("2 * -3", None, -6),
    ("-(1 + 2)", None, -3),
    (".5 + 1.", None, 1.5),
    ("  1+1  ", None, 2),
    ("price * qty", {"price": 2.5, "qty": 4}, 10.0),
    ("a_1 + b2", {"a_1": 1, "b2": 2}, 3),
    ("2*(3+(4-1))", None, 12),
    ("min", {"min": 4}, 4),     # a bare name is still a variable
])
def test_old(expr, vars, expected):
    assert evaluate(expr, vars) == expected

@pytest.mark.parametrize("expr", ["1 / 0", "1 +", "2 3", "(1", "1)", "x", "1 $ 2", "", "()", "* 2", "1 / (2 - 2)"])
def test_old_errors(expr):
    with pytest.raises(CalcError):
        evaluate(expr)

def test_calcerror_is_valueerror():
    assert issubclass(CalcError, ValueError)

# ---- module split ----
def test_pipeline_pieces():
    toks = tokenizer.tokenize("1 + 2 * x")
    assert isinstance(toks, list)
    tree = parsing.parse(toks)
    assert evaluator.evaluate(tree, {"x": 4}) == 9
    assert evaluator.evaluate(parsing.parse(tokenizer.tokenize("3 * 3"))) == 9

def test_errors_from_every_stage_are_calc_errors():
    with pytest.raises(calc.CalcError):
        tokenizer.tokenize("1 # 2")
    with pytest.raises(calc.CalcError):
        parsing.parse(tokenizer.tokenize("(1 +"))
    with pytest.raises(calc.CalcError):
        evaluator.evaluate(parsing.parse(tokenizer.tokenize("y + 1")))
    with pytest.raises(calc.CalcError):
        evaluator.evaluate(parsing.parse(tokenizer.tokenize("1 / 0")))

def test_evaluator_variables_optional():
    assert evaluator.evaluate(parsing.parse(tokenizer.tokenize("2 + 2"))) == 4

# ---- power ----
@pytest.mark.parametrize("expr,expected", [
    ("2 ^ 3", 8),
    ("2 ^ 3 ^ 2", 512),
    ("-2 ^ 2", -4),
    ("(-2) ^ 2", 4),
    ("2 ^ -1", 0.5),
    ("2 ^ - 2 ^ 2", 2 ** -4),
    ("2 * 3 ^ 2", 18),
    ("3 ^ 2 * 2", 18),
    ("12 / 2 ^ 2", 3),
    ("2 ^ 0.5 * 2 ^ 0.5", pytest.approx(2.0)),
    ("-2 ^ -2", -0.25),
    ("1 + 2 ^ 3 - 1", 8),
    ("x ^ 2", 49),
])
def test_power(expr, expected):
    assert evaluate(expr, {"x": 7}) == expected

@pytest.mark.parametrize("expr", ["(-8) ^ 0.5", "0 ^ -1", "2 ^", "^ 2", "2 ^ ^ 3"])
def test_power_errors(expr):
    with pytest.raises(CalcError):
        evaluate(expr)

# ---- functions ----
@pytest.mark.parametrize("expr,expected", [
    ("min(3, 1, 2)", 1),
    ("max(3, 1, 2)", 3),
    ("min(5)", 5),
    ("abs(-4)", 4),
    ("abs(2 - 7)", 5),
    ("max(1, 2 + 3 * 4, 5)", 14),
    ("min(max(1, 2), 3) + 1", 3),
    ("max(-1, -2) ^ 2", 1),
    ("abs(-2) ^ 3", 8),
    ("-abs(3)", -3),
    ("2 * max(x, 10)", 20),
    ("max(min(4, 9), abs(-6))", 6),
    ("min(1.5, 2)", 1.5),
])
def test_functions(expr, expected):
    assert evaluate(expr, {"x": 3}) == expected

@pytest.mark.parametrize("expr", [
    "min()", "max()", "abs()", "abs(1, 2)", "foo(1)", "min(1,)", "min(,1)", "min(1 2)", "max(1", "min 1, 2", "1, 2", "(1, 2)",
])
def test_function_errors(expr):
    with pytest.raises(CalcError):
        evaluate(expr)
