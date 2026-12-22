"""Write one JSON schema per form type to schemas/ (the files the intake app reuses)."""
import json
from pathlib import Path

from . import forms, states

DIR = Path(__file__).resolve().parent.parent / "schemas"


def write_all() -> list[Path]:
    states.load_all()
    DIR.mkdir(exist_ok=True)
    out = []
    for ft in forms.FORM_TYPES:
        p = DIR / f"{ft}.schema.json"
        p.write_text(json.dumps(forms.schema_for(ft), indent=2) + "\n")
        out.append(p)
    return out


if __name__ == "__main__":
    for p in write_all():
        print(p.name)
