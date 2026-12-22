"""Intent: a fresh checkout must not silently render another revision of a blank form (the IRS's "current" fw2.pdf became the 2027 W-2
while this was built). Fixture: the cached IRS blank for the 2026 W-2."""
import hashlib
import shutil

import pytest

from taibench import render_pdf


def test_a_blank_that_is_not_the_pinned_revision_is_refused_and_discarded(tmp_path, monkeypatch):
    url = render_pdf.BLANKS["w2_2026"][0]
    cached = render_pdf.blank_path("w2_2026")
    monkeypatch.setattr(render_pdf, "ASSETS", tmp_path)
    copy = tmp_path / url.split("//", 1)[1].replace("/", "_")
    shutil.copy(cached, copy)
    assert render_pdf.blank_path("w2_2026") == copy
    copy.write_bytes(copy.read_bytes() + b"\n% another revision")
    with pytest.raises(RuntimeError, match="not the pinned blank"):
        render_pdf.blank_path("w2_2026")
    assert not copy.exists()


def test_every_layout_has_a_pinned_hash_of_the_form_it_uses():
    from taibench import states
    states.load_all()
    for layout, (url, _, _) in render_pdf.BLANKS.items():
        assert url in render_pdf.BLANK_HASHES, layout
        assert hashlib.sha256(render_pdf.blank_path(layout).read_bytes()).hexdigest() == render_pdf.BLANK_HASHES[url]
