from errors import CalcError
from evaluator import evaluate as _evaluate
from parsing import parse
from tokenizer import tokenize

__all__ = ["CalcError", "evaluate"]


def evaluate(expr, variables=None):
    return _evaluate(parse(tokenize(expr)), variables)
