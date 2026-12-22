import random

import pytest

from taibench import forms


@pytest.fixture(scope="session")
def truths():
    """A few documents of every layout, built from fixed seeds."""
    out = []
    for ft, layout, _ in forms.LAYOUTS:
        for seed in range(12):
            t, meta = forms.make_truth(ft, layout, random.Random(seed))
            out.append((ft, layout, t, meta))
    return out
