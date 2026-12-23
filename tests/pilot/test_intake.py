"""Intent: flow steps 1 and 2 of the captain's brief: intake by drag and drop or a watched folder of PDF, JPG, PNG and HEIC with pages split,
and each page classified as W-2, 1099-INT, -DIV, -NEC, -R, 1098, SSA-1099, brokerage page, or other (which goes to manual entry); and a defect
found in the pilot training run: a 1099-R the model called a 1099-INT was read against the wrong boxes and could not be given another type.
Fixtures: the bench generator's synthetic forms (clean scans and phone photos); the model is a scripted stand-in."""
import io
import json

import pillow_heif
import pytest
from PIL import Image

from conftest import load_document, misread_as_1099int
from model_stub import ScriptedModel
from taipilot import forms, imaging, pipeline, review
from taipilot.worker import Worker


def as_pdf(images):
    pages = [Image.open(i).convert("RGB") for i in images]
    buf = io.BytesIO()
    pages[0].save(buf, "PDF", save_all=True, append_images=pages[1:], resolution=150)
    return buf.getvalue()


def as_heic(path):
    buf = io.BytesIO()
    pillow_heif.from_pillow(Image.open(path).convert("RGB")).save(buf, quality=90)
    return buf.getvalue()


def test_pdf_jpg_png_and_heic_are_split_into_one_page_image_each(synthetic):
    w2, i, r = synthetic("w2"), synthetic("1099int"), synthetic("1099r")
    pdf = imaging.split_pages("scan.pdf", as_pdf([w2["path"], i["path"], r["path"]]))
    assert len(pdf) == 3 and all(p.mime == "image/png" and min(p.w, p.h) > 1000 for p in pdf)
    assert len(imaging.split_pages("a.png", w2["path"].read_bytes())) == 1
    jpg = imaging.split_pages("a.JPG", w2["phone"].read_bytes())
    assert len(jpg) == 1 and jpg[0].mime == "image/jpeg"
    heic = imaging.split_pages("IMG_0001.HEIC", as_heic(w2["phone"]))
    assert len(heic) == 1 and heic[0].mime == "image/jpeg"


def test_a_phone_photo_with_exif_rotation_is_turned_upright():
    img = Image.new("RGB", (300, 200), "white")
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was held sideways: rotate 90 degrees clockwise to read
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    page = imaging.split_pages("photo.jpg", buf.getvalue())[0]
    assert (page.w, page.h) == (200, 300)


@pytest.mark.parametrize("name,data", [("notes.txt", b"hello"), ("broken.pdf", b"%PDF-1.4 not really"), ("broken.png", b"\x89PNG nope"), ("empty.jpg", b"")])
def test_unreadable_files_are_refused_with_a_message_naming_the_file(name, data):
    with pytest.raises(imaging.IntakeError, match=name):
        imaging.split_pages(name, data)


def test_each_page_is_classified_and_an_unrecognised_page_waits_for_manual_entry(vault, settings, synthetic):
    w2, i = synthetic("w2"), synthetic("1099int")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}, {"form": "other", "truth": {}}, {"form": "1099int", "truth": i["truth"]}])
    settings.ollama_host = model.url
    cid = pipeline.client_id_for(vault, "Pat Example")
    fid, note = pipeline.ingest(vault, cid, "scan.pdf", as_pdf([w2["path"], w2["path"], i["path"]]), "upload", "avery")
    assert "3 page(s)" in note
    pipeline.process_file(vault, settings, fid)
    docs = vault.q("SELECT form_type, status FROM docs ORDER BY id")
    assert [(d["form_type"], d["status"]) for d in docs] == [("w2", "review"), ("other", "manual"), ("1099int", "review")]
    assert [p["form_class"] for p in vault.q("SELECT form_class FROM pages ORDER BY idx")] == ["w2", "other", "1099int"]
    assert vault.one("SELECT count(*) n FROM findings WHERE code='manual_entry'")["n"] == 1
    model.close()


def test_consecutive_brokerage_pages_are_one_statement_document(vault, settings, synthetic):
    st = {"form": "statement", "truth": {"broker_name": "Fake Brokerage", "form_1099_int": None, "form_1099_div": None}}
    model = ScriptedModel([st, st, {"form": "w2", "truth": synthetic("w2")["truth"]}])
    settings.ollama_host = model.url
    w = synthetic("w2")["path"]
    fid, _ = pipeline.ingest(vault, pipeline.client_id_for(vault, "Pat"), "stmt.pdf", as_pdf([w, w, w]), "upload", "avery")
    pipeline.process_file(vault, settings, fid)
    assert [(d["form_type"], len(json.loads(d["page_ids"]))) for d in vault.q("SELECT * FROM docs ORDER BY id")] == [("statement", 2), ("w2", 1)]
    model.close()


def test_a_manual_page_becomes_a_form_the_preparer_types_by_hand(vault, settings, synthetic):
    model = ScriptedModel([{"form": "other", "truth": {}}])
    settings.ollama_host = model.url
    fid, _ = pipeline.ingest(vault, pipeline.client_id_for(vault, "Pat"), "x.png", synthetic("w2")["path"].read_bytes(), "upload", "avery")
    pipeline.process_file(vault, settings, fid)
    did = vault.one("SELECT id FROM docs")["id"]
    pipeline.set_manual_type(vault, did, "1099nec", "avery")
    assert vault.one("SELECT form_type, status FROM docs")["status"] == "review"
    assert vault.one("SELECT count(*) n FROM fields WHERE doc_id=? AND value_read IS NULL", (did,))["n"] > 20
    with pytest.raises(ValueError):
        pipeline.set_manual_type(vault, did, "w2", "avery")
    model.close()


def test_a_page_read_as_the_wrong_form_is_read_again_as_the_form_the_preparer_picks(vault, settings, synthetic):
    r = synthetic("1099r")
    model = ScriptedModel([{"form": "1099int", "truth": misread_as_1099int(r["truth"]), "read_as": {"1099r": r["truth"]}}])
    did = load_document(vault, settings, model, r)
    assert vault.one("SELECT form_type FROM docs")["form_type"] == "1099int"
    review.correct_field(vault, "avery", did, "payer_name", "Typed under the wrong form")

    pipeline.change_type(vault, did, "1099r", "avery")
    assert tuple(vault.one("SELECT form_type, status FROM docs WHERE id=?", (did,))) == ("1099r", "reading")
    assert vault.one("SELECT count(*) n FROM fields WHERE doc_id=?", (did,))["n"] == 0
    assert vault.one("SELECT status FROM files")["status"] == "queued"
    pipeline.change_type(vault, did, "1099r", "avery")  # a double click sends the change twice; the second is a no-op, not an error
    entries = [(e["preparer"], e["doc_id"], e["old"], e["new"]) for e in vault.q("SELECT * FROM audit WHERE action='change_form_type'")]
    assert entries == [("avery", did, "1099int", "1099r")]

    assert Worker(vault, settings).run_queue_once() is True
    assert tuple(vault.one("SELECT id, form_type, status FROM docs")) == (did, "1099r", "review")
    assert vault.one("SELECT status FROM files")["status"] == "done"
    rows = {f["path"]: f for f in vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,))}
    assert list(rows) == [p for p, *_ in forms.leaves("1099r")]
    assert rows["box1_gross_distribution"]["value_read"] == r["truth"]["box1_gross_distribution"]
    assert rows["payer_name"]["value_read"] == r["truth"]["payer_name"] and not rows["payer_name"]["corrected"]
    classified = [b for b in model.requests if list(b["format"]["properties"]) == ["form"]]
    reread = [b for b in model.requests[-3:] if b["format"].get("$id") == "tax-intake/1099r"]
    assert len(classified) == 1 and len(reread) == 2  # the page is not classified again; it is read twice as the picked form
    assert vault.audit_intact()
    model.close()


def test_a_form_given_another_type_while_its_file_is_still_being_read_is_read_before_the_file_is_done(vault, settings, synthetic):
    """A preparer can open the first form of a long file and change its type while later pages are still being read; the file must go back in
    the queue, not be marked done with that form left waiting."""
    r, w2 = synthetic("1099r"), synthetic("w2")
    model = ScriptedModel([{"form": "1099int", "truth": misread_as_1099int(r["truth"])}, {"form": "w2", "truth": w2["truth"], "read_as": {"1099r": r["truth"]}}])
    settings.ollama_host = model.url

    def change_first_form_while_the_second_is_read(body):
        if body["format"].get("$id") == "tax-intake/w2" and not vault.q("SELECT 1 FROM audit WHERE action='change_form_type'"):
            pipeline.change_type(vault, vault.one("SELECT id FROM docs ORDER BY id")["id"], "1099r", "avery")

    model.before = change_first_form_while_the_second_is_read
    fid, _ = pipeline.ingest(vault, pipeline.client_id_for(vault, "Pat"), "two.pdf", as_pdf([r["path"], w2["path"]]), "upload", "avery")
    pipeline.process_file(vault, settings, fid)
    assert vault.one("SELECT status FROM files")["status"] == "queued"
    assert [tuple(d) for d in vault.q("SELECT form_type, status FROM docs ORDER BY id")] == [("1099r", "reading"), ("w2", "review")]
    pipeline.process_file(vault, settings, fid)
    assert vault.one("SELECT status FROM files")["status"] == "done"
    first = vault.one("SELECT id, status FROM docs ORDER BY id")
    assert first["status"] == "review"
    gross = vault.one("SELECT value_read FROM fields WHERE doc_id=? AND path='box1_gross_distribution'", (first["id"],))["value_read"]
    assert gross == r["truth"]["box1_gross_distribution"]
    model.close()


def test_the_type_of_an_approved_form_or_a_change_to_the_same_type_is_refused(vault, settings, synthetic):
    r = synthetic("1099r")
    model = ScriptedModel([{"form": "1099int", "truth": misread_as_1099int(r["truth"])}])
    did = load_document(vault, settings, model, r)
    for bad in ("1099int", "other", "1099x"):
        with pytest.raises(ValueError, match="different form type"):
            pipeline.change_type(vault, did, bad, "avery")
    review.approve_doc(vault, "avery", did)
    with pytest.raises(ValueError, match="reopen an approved form first"):
        pipeline.change_type(vault, did, "1099r", "avery")
    assert tuple(vault.one("SELECT form_type, status FROM docs")) == ("1099int", "approved")
    assert vault.one("SELECT count(*) n FROM audit WHERE action='change_form_type'")["n"] == 0
    model.close()


def test_a_page_waiting_for_manual_entry_can_be_read_as_the_form_the_preparer_picks(vault, settings, synthetic):
    nec = synthetic("1099nec")
    model = ScriptedModel([{"form": "other", "truth": {}, "read_as": {"1099nec": nec["truth"]}}])
    did = load_document(vault, settings, model, nec)
    assert vault.one("SELECT status FROM docs")["status"] == "manual"
    pipeline.change_type(vault, did, "1099nec", "avery")
    pipeline.process_file(vault, settings, vault.one("SELECT file_id FROM docs")["file_id"])
    assert tuple(vault.one("SELECT form_type, status FROM docs")) == ("1099nec", "review")
    paid = vault.one("SELECT value_read FROM fields WHERE doc_id=? AND path='box1_nonemployee_compensation'", (did,))["value_read"]
    assert paid == nec["truth"]["box1_nonemployee_compensation"]
    assert vault.one("SELECT count(*) n FROM findings WHERE code='manual_entry'")["n"] == 0
    model.close()


def test_the_same_file_is_not_stored_twice_for_a_client(vault, synthetic):
    data = synthetic("w2")["path"].read_bytes()
    cid = pipeline.client_id_for(vault, "Pat")
    assert pipeline.ingest(vault, cid, "a.png", data, "upload", "avery")[0] is not None
    fid, note = pipeline.ingest(vault, cid, "copy.png", data, "upload", "avery")
    assert fid is None and "already received" in note


def test_watched_folder_files_are_stored_under_the_subfolder_client_and_removed_from_disk(vault, settings, synthetic):
    root = settings.watch_dir
    (root / "Pat Example").mkdir(parents=True)
    good = root / "Pat Example" / "w2.png"
    good.write_bytes(synthetic("w2")["path"].read_bytes())
    loose = root / "scan.jpg"
    loose.write_bytes(synthetic("1099int")["phone"].read_bytes())
    bad = root / "Pat Example" / "broken.pdf"
    bad.write_bytes(b"%PDF nothing")
    worker = Worker(vault, settings, settle_seconds=0)
    assert worker.scan_inbox() == 0  # first sight: the size may still be changing
    assert worker.scan_inbox() == 2
    clients = {r["name"] for r in vault.q("SELECT name FROM clients")}
    assert clients == {"Pat Example", "Unassigned"}
    assert not good.exists() and not loose.exists() and not bad.exists()
    assert (root / "_failed" / "Pat Example" / "broken.pdf").exists()
    assert "could not be opened" in (root / "_failed" / "Pat Example" / "broken.pdf.txt").read_text()


def test_a_file_still_being_written_is_not_taken(vault, settings, synthetic):
    f = settings.watch_dir / "w2.png"
    f.parent.mkdir(parents=True)
    data = synthetic("w2")["path"].read_bytes()
    f.write_bytes(data[:1000])
    worker = Worker(vault, settings, settle_seconds=0)
    worker.scan_inbox()
    f.write_bytes(data)  # the copy finishes between two scans
    assert worker.scan_inbox() == 0 and f.exists()
    assert worker.scan_inbox() == 1


def test_a_watched_file_that_vanishes_before_it_is_read_does_not_end_the_worker(vault, settings, synthetic, monkeypatch):
    """An OSError on one watched file, or any error in a worker pass, is recorded and the worker keeps running."""
    root = settings.watch_dir
    root.mkdir(parents=True)
    gone, kept = root / "a-gone.png", root / "b-kept.png"
    data = synthetic("w2")["path"].read_bytes()
    gone.write_bytes(data)
    kept.write_bytes(data[:-1] + b"\x00")
    real = type(gone).read_bytes

    def read_bytes(self):
        if self.name == "a-gone.png":
            raise FileNotFoundError(self.name)
        return real(self)

    monkeypatch.setattr(type(gone), "read_bytes", read_bytes)
    worker = Worker(vault, settings, settle_seconds=0)
    worker.scan_inbox()
    assert worker.scan_inbox() == 1 and "a-gone.png" in worker.last_error and not kept.exists()
    monkeypatch.setattr(pipeline, "process_file", lambda *a: (_ for _ in ()).throw(OSError("disk")))
    vault.x("UPDATE files SET status='queued'")
    assert worker.tick() is True and worker.last_error == "disk"
    monkeypatch.setattr(worker, "scan_inbox", lambda: (_ for _ in ()).throw(RuntimeError("odd")))
    assert worker.tick() is False and worker.last_error == "odd"
