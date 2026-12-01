from pathlib import Path

from mars_suit_operator.knowledge.retrieve import load_notes, retrieve

NOTES = Path(__file__).resolve().parents[1] / "src/mars_suit_operator/knowledge/notes"


def test_notes_have_sources_and_urls():
    notes = load_notes()
    assert len(notes) >= 6
    for note in notes:
        assert note["source_name"]
        assert note["source_url"].startswith("http")
        assert "retrieved" in note or "2026" in note.get("source_url", "")


def test_retrieve_pressure_cites_fact_sheet():
    hits = retrieve("What is the surface pressure on Mars?")
    assert hits
    assert any("6.36" in h.passage and "nssd" in h.source_url.lower() for h in hits)


def test_retrieve_co2_limit():
    hits = retrieve("NASA maximum CO2 mmHg scrubber RCA")
    assert hits
    assert any("3 mmHg" in h.passage or "3 mmHg" in h.title for h in hits) or any(
        "3 mmHg" in h.passage for h in hits
    )
    assert any("ntrs.nasa.gov" in h.source_url for h in hits)


def test_empty_question():
    assert retrieve("   ") == []
