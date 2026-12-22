"""Score a model's JSON against ground truth, field by field, and decide the pass gate."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from . import forms

PASS_RATE = 0.995  # share of filled core fields that must be right on the held-out set; zero invented values are allowed


def normalize(kind: str, v):
    """Canonical form for comparison; None means empty."""
    if v is None:
        return None
    if kind == forms.BOOL:
        return bool(v)
    s = str(v).strip()
    if kind == forms.MONEY:
        c = re.sub(r"[\s$,]", "", s)
        if c == "" or re.fullmatch(r"\.0*", c):  # state forms print ".00" in every empty amount box; reading only that is an empty box
            return None
        try:
            return str(Decimal(c).quantize(Decimal("0.01")))
        except InvalidOperation:
            return "?" + c
    if kind == forms.TIN:
        d = re.sub(r"\D", "", s)
        return d or None
    if kind == forms.CODE:
        c = re.sub(r"\s", "", s).upper()
        return c or None
    c = re.sub(r"[^0-9a-z]", "", s.casefold())
    return c or None


def _get(doc, path: str):
    cur = doc
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            i = int(part[1:-1])
            cur = cur[i] if isinstance(cur, list) and i < len(cur) else None
        else:
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is None:
            return None
    return cur


def box_name(path: str) -> str:
    return re.sub(r"^\w+\[\d+\]\.", "", path)


def _row(form_type: str, path: str, f, tv, av) -> dict:
    t, a = normalize(f.kind, tv), normalize(f.kind, av)
    if form_type in forms.ZERO_IS_BLANK and f.kind == forms.MONEY:
        t, a = (None if x in ("0.00", None) else x for x in (t, a))
    if f.kind == forms.BOOL:
        filled = bool(t)
        outcome = "right" if (a or False) == (t or False) else "wrong"
        if not filled and outcome == "wrong":
            outcome = "invented"
        elif not filled:
            outcome = "blank_ok"
    elif t is None:
        outcome = "blank_ok" if a is None else "invented"
    elif a is None:
        outcome = "missed"
    else:
        outcome = "right" if a == t else "wrong"
    return {"path": path, "box": box_name(path), "core": f.core, "kind": f.kind, "outcome": outcome}


def score_doc(form_type: str, truth: dict, answer: dict | None) -> list[dict]:
    """One row per scored field: outcome is right, wrong, missed (truth filled, answer empty), blank_ok or invented.

    Items the answer adds beyond the truth's list are scored against blank boxes, so a value invented there reaches the gate."""
    rows = [_row(form_type, path, f, tv, _get(answer, path) if answer is not None else None) for path, tv, f in forms.iter_leaves(form_type, truth)]
    if form_type in forms.ARRAYS and answer is not None:
        key, fields = forms.ARRAYS[form_type]
        items = answer.get(key) if isinstance(answer.get(key), list) else []
        for i in range(len(truth[key]), len(items)):
            if isinstance(items[i], dict):
                rows += [_row(form_type, f"{key}[{i}].{f.key}", f, None, items[i].get(f.key)) for f in fields]
    return rows


def parse_answer(content: str) -> dict | None:
    try:
        v = json.loads(content)
    except (TypeError, ValueError):
        return None
    return v if isinstance(v, dict) else None


def summarize(rows: list[dict]) -> dict:
    """Counts over scored field rows."""
    filled = [r for r in rows if r["outcome"] in ("right", "wrong", "missed") and not (r["kind"] == forms.BOOL and r["outcome"] == "blank_ok")]
    core = [r for r in filled if r["core"]]
    right = lambda rs: sum(r["outcome"] == "right" for r in rs)
    return {"filled": len(filled), "filled_right": right(filled), "core_filled": len(core), "core_right": right(core),
            "blank": sum(r["outcome"] in ("blank_ok", "invented") and r["kind"] != forms.BOOL for r in rows),
            "invented": sum(r["outcome"] == "invented" and r["kind"] != forms.BOOL for r in rows)}


def rate(num: int, den: int) -> float | None:
    return num / den if den else None


def gate(s: dict) -> dict:
    """Pass when at least 99.5% of filled core fields are right and no value was invented in a blank box."""
    r = rate(s["core_right"], s["core_filled"])
    return {"core_rate": r, "invented": s["invented"], "pass": r is not None and r >= PASS_RATE and s["invented"] == 0}


def group(items: list[tuple[dict, list[dict]]], keyfn) -> dict:
    """items: (meta, rows) pairs -> {key: summary + pages + seconds}."""
    acc = defaultdict(list)
    for meta, rows in items:
        acc[keyfn(meta)].append((meta, rows))
    out = {}
    for k, pairs in acc.items():
        s = summarize([r for _, rows in pairs for r in rows])
        secs = sorted(m["seconds"] / max(m["pages"], 1) for m, _ in pairs)
        s["docs"] = len(pairs)
        s["median_sec_per_page"] = secs[len(secs) // 2] if secs else None
        out[k] = s
    return out
