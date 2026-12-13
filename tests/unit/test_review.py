from __future__ import annotations

from pathlib import Path

from freight_invoice_reader import read_path
from freight_invoice_reader.parse.document import recheck
from freight_invoice_reader.review import review_batch


def _docs(samples: dict[str, Path], *names: str):
    return [read_path(samples[n]) for n in names]


def test_exact_match_is_clean(samples: dict[str, Path]) -> None:
    docs = _docs(samples, "ratecon2", "exact")
    r = review_batch(docs)
    assert r[1].state == "matched"
    assert r[1].difference == 0
    assert r[1].status == "ok"
    assert r[0].state == "rate_confirmation"
    assert r[0].matched_with == [1]


def test_overbilling_names_the_charge_that_explains_it(samples: dict[str, Path]) -> None:
    docs = _docs(samples, "ratecon", "over")
    r = review_batch(docs)[1]
    assert r.state == "over"
    assert r.agreed == 1682.50
    assert r.billed == 1832.50
    assert r.difference == 150.00
    assert [(e.description, e.amount) for e in r.extras] == [("Detention (2 hrs)", 150.0)]
    assert r.explained == 150.00
    assert r.status == "review"
    assert "150.00 over the rate confirmation" in r.problems[0]


def test_no_rate_confirmation_is_not_an_error(samples: dict[str, Path]) -> None:
    r = review_batch(_docs(samples, "style_b"))[0]
    assert r.state == "no_rate_confirmation"
    assert r.status == "ok"


def test_same_invoice_twice_is_a_duplicate(samples: dict[str, Path]) -> None:
    a, b = _docs(samples, "over", "over")
    b.filename = "over copy.pdf"
    r = review_batch([a, b])
    assert r[0].duplicates == [1]
    assert r[1].duplicates == [0]
    assert "over copy.pdf" in r[0].problems[0]
    assert r[0].status == "review"


def test_same_number_different_total_is_called_out(samples: dict[str, Path]) -> None:
    a, b = _docs(samples, "over", "over")
    b.fields["total"].value = "$1,700.00"
    assert "different total" in review_batch([a, b])[0].problems[-1]


def test_same_load_and_total_with_another_invoice_number_is_a_duplicate(samples: dict[str, Path]) -> None:
    a, b = _docs(samples, "over", "over")
    b.fields["invoice_number"].value = "SH-99999"
    assert "same load reference and total" in review_batch([a, b])[0].problems[0]


def test_different_invoices_are_not_duplicates(samples: dict[str, Path]) -> None:
    r = review_batch(_docs(samples, "style_a", "style_b", "style_c"))
    assert all(not x.duplicates for x in r)


def test_conflicting_rate_confirmations_are_flagged(samples: dict[str, Path]) -> None:
    docs = _docs(samples, "ratecon", "ratecon", "over")
    docs[1].fields["total"].value = "$1,600.00"
    r = review_batch(docs)[2]
    assert "disagree" in r.problems[0]
    assert r.status == "review"


def test_under_billing_is_reported(samples: dict[str, Path]) -> None:
    docs = _docs(samples, "ratecon2", "exact")
    docs[1].fields["total"].value = "$850.00"
    r = review_batch(docs)[1]
    assert r.state == "under"
    assert r.difference == -50.00
    assert r.extras == []


def test_references_too_short_do_not_match(samples: dict[str, Path]) -> None:
    docs = _docs(samples, "ratecon2", "exact")
    docs[0].fields["load_number"].value = "1"
    docs[1].fields["load_number"].value = "1"
    assert review_batch(docs)[1].state == "no_rate_confirmation"


def test_recheck_after_an_edit_clears_and_raises_warnings(samples: dict[str, Path]) -> None:
    d = read_path(samples["mismatch"])
    assert d.status == "review"
    d.fields["total"].value = "$500.00"
    assert recheck(d).status == "ok"
    d.fields["total"].value = "$600.00"
    assert "add up to 500.00" in recheck(d).warnings[0]
    assert recheck(d).warnings == recheck(d).warnings


def test_an_empty_batch_gives_no_reviews() -> None:
    assert review_batch([]) == []
