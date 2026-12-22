"""State packs. A pack adds a state's cities, box-filling hooks for the federal forms and its own state forms.

To add a state, write `taibench/states/<xx>.py` with a `register()` that fills `forms.STATE_HOOKS`, calls `forms.register_form`
for each state form and `render_pdf.register` for each PDF layout, then add the module to `PACKS` below.
"""
from importlib import import_module

PACKS = {"NY": "taibench.states.ny"}


def load(code: str):
    """Import a pack and register its forms; returns the module."""
    mod = import_module(PACKS[code])
    mod.register()
    return mod


def load_all():
    return {code: load(code) for code in PACKS}
