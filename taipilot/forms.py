"""Form catalog from the bench's JSON schemas: field paths, labels and kinds in the order a form prints them."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

TITLES = {"w2": "W-2", "w2_sheet": "W-2 payroll sheet", "1099int": "1099-INT", "1099div": "1099-DIV", "1099nec": "1099-NEC", "1099r": "1099-R",
          "1098": "1098", "ssa1099": "SSA-1099", "statement": "Brokerage statement", "other": "Other (manual entry)"}
FORM_TYPES = [k for k in TITLES if k != "other"]
# What each form is, in a few plain words, for the form type list on a page the app could not recognise.
FORM_HELP = {"w2": "Wage and tax statement from an employer", "w2_sheet": "A payroll company's page holding several W-2s", "1099int": "Interest income from a bank",
             "1099div": "Dividends and distributions", "1099nec": "Pay for work as a contractor", "1099r": "Pensions, annuities and retirement plans",
             "1098": "Mortgage interest paid", "ssa1099": "Social Security benefits", "statement": "A broker's year-end statement with 1099 sections"}


def schema_dir() -> Path:
    here = Path(__file__).resolve().parent
    for d in (here / "schemas", here.parent / "schemas"):
        if d.is_dir():
            return d
    raise FileNotFoundError("form schemas not found")


@lru_cache(maxsize=None)
def schema_for(form_type: str) -> dict:
    return json.loads((schema_dir() / f"{form_type}.schema.json").read_text())


def _kind(key: str, spec: dict) -> str:
    if spec.get("type") == "boolean":
        return "bool"
    if "decimal point" in spec.get("description", ""):
        return "money"
    if re.search(r"(ssn|tin|ein)$", key):
        return "tin"
    if key.endswith("_code") or key.endswith("codes") and "occupation" not in key:
        return "code"
    return "text"


def _label(spec: dict) -> str:
    return spec.get("description", "").split(", as printed")[0]


def leaves(form_type: str, data: dict | None = None):
    """Yield (path, label, kind, value) in printed order; arrays follow the data's length, objects that are null yield their keys as null."""
    data = data or {}

    def walk(schema, node, prefix, lab):
        for key, spec in schema["properties"].items():
            val = node.get(key) if isinstance(node, dict) else None
            path = f"{prefix}{key}"
            types = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
            if "object" in types:
                yield from walk(spec, val, path + ".", lab + (spec.get("title", key) + ": " if spec.get("title") else ""))
            elif "array" in types:
                items = val if isinstance(val, list) else []
                for i, item in enumerate(items):
                    yield from walk(spec["items"], item, f"{path}[{i}].", f"{spec['items'].get('title', 'Item')} #{i + 1}: ")
            else:
                yield path, lab + _label(spec), _kind(key, spec), val

    yield from walk(schema_for(form_type), data, "", "")


def get_path(data: dict, path: str):
    node = data
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            node = node[int(part[1:-1])]
        else:
            node = (node or {}).get(part)
        if node is None:
            return None
    return node


def box_of(path: str) -> str:
    """The short name a person sees in a box column: the field's last key."""
    return path.rsplit(".", 1)[-1]
