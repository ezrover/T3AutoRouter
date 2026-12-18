"""Layered settings: defaults < environment < explicit overrides.

load(env, **overrides) -> Settings. `env` is a dict of strings (not os.environ).
Environment keys:
  HTTP_RETRIES        int >= 0           ("0" means no retries)
  HTTP_BACKOFF_BASE   float > 0
  HTTP_BACKOFF_CAP    float > 0
  HTTP_RETRY_POST     true/false         (case-insensitive: 1,true,yes / 0,false,no)
  HTTP_TIMEOUT        float >= 0 or "none"; 0 and "none" both mean no timeout (None)
  HTTP_DEADLINE       float >= 0 or "none"; "none" means no limit (None); 0 is a real
                      limit of zero seconds
An empty string in env is treated as "not set". Explicit overrides use the same
names without prefix, lower case (retries=, backoff_base=, ...) with already
typed values; an override whose value is None is treated as "not given". An
override wins over the environment, which wins over defaults.DEFAULTS, and a
falsy-but-given value (retries=0, retry_post=False) is a real value.
Invalid values raise ValueError; unknown override names raise TypeError.
"""
from dataclasses import dataclass
from typing import Optional

from defaults import DEFAULTS


@dataclass(frozen=True)
class Settings:
    retries: int
    backoff_base: float
    backoff_cap: float
    retry_post: bool
    timeout: Optional[float]
    deadline: Optional[float]


def _bool(text):
    t = text.strip().lower()
    if t in ("1", "true", "yes"):
        return True
    if t in ("0", "false", "no"):
        return False
    raise ValueError(f"bad boolean {text!r}")


def _opt_float(text):
    return None if text.strip().lower() == "none" else float(text)


def load(env, **overrides) -> Settings:
    unknown = set(overrides) - set(DEFAULTS)
    if unknown:
        raise TypeError(f"unknown settings {sorted(unknown)}")
    vals = dict(DEFAULTS)

    def env_val(key):
        v = env.get(key)
        return None if v is None or v == "" else v

    parsers = {
        "retries": ("HTTP_RETRIES", int),
        "backoff_base": ("HTTP_BACKOFF_BASE", float),
        "backoff_cap": ("HTTP_BACKOFF_CAP", float),
        "retry_post": ("HTTP_RETRY_POST", _bool),
        "timeout": ("HTTP_TIMEOUT", _opt_float),
        "deadline": ("HTTP_DEADLINE", _opt_float),
    }
    for key, (env_key, parse) in parsers.items():
        raw = env_val(env_key)
        if raw is not None:
            vals[key] = parse(raw)
        if overrides.get(key) is not None:
            vals[key] = overrides[key]
    if vals["timeout"] == 0:
        vals["timeout"] = None
    if vals["retries"] < 0 or vals["backoff_base"] <= 0 or vals["backoff_cap"] <= 0:
        raise ValueError("invalid settings")
    return Settings(**vals)
