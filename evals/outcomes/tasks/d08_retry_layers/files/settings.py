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
    env_retries = env.get("HTTP_RETRIES")
    vals["retries"] = overrides.get("retries") or (int(env_retries) if env_retries else None) or DEFAULTS["retries"]
    vals["backoff_base"] = overrides.get("backoff_base") or float(env.get("HTTP_BACKOFF_BASE") or DEFAULTS["backoff_base"])
    vals["backoff_cap"] = overrides.get("backoff_cap") or float(env.get("HTTP_BACKOFF_CAP") or DEFAULTS["backoff_cap"])
    vals["retry_post"] = overrides.get("retry_post") or bool(env.get("HTTP_RETRY_POST", DEFAULTS["retry_post"]))
    t = overrides.get("timeout") or env.get("HTTP_TIMEOUT") or DEFAULTS["timeout"]
    vals["timeout"] = _opt_float(str(t)) or None
    d = overrides.get("deadline") or env.get("HTTP_DEADLINE") or DEFAULTS["deadline"]
    vals["deadline"] = None if d is None else _opt_float(str(d))
    if vals["retries"] < 0 or vals["backoff_base"] <= 0 or vals["backoff_cap"] <= 0:
        raise ValueError("invalid settings")
    return Settings(**vals)
