from app.pdf import build_pdf


def test_pdf():
    assert build_pdf("L’idée <test>", [("A", {"k": ["é €"]})]).startswith(b"%PDF")
