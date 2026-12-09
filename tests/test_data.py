import io
import struct
import zipfile

import pytest

from ccg.build import quote_list
from ccg.data import load_data, parse_atlasti

PS = chr(0x2029)

APRX = """<?xml version="1.0" encoding="utf-8"?>
<storedHU name="demo" version="23.2.100">
  <media>
    <medium guid="m1" name="P01.docx" content="c1"/>
    <medium guid="m2" name="P02.docx" content="c2"/>
  </media>
  <documents>
    <document name="P01" medium="m1">
      <layer>
        <quotation guid="q1"><location><segmentedTextLoc sSegment="0" sOffset="0" eSegment="0" eOffset="14"/></location></quotation>
        <quotation guid="q2"/>
        <quotation guid="q3"><location><segmentedTextLoc sSegment="1" sOffset="0" eSegment="2" eOffset="6"/></location></quotation>
      </layer>
    </document>
    <document name="P02" medium="m2">
      <layer>
        <quotation guid="q4"><comment>note</comment><location><segmentedTextLoc sSegment="0" sOffset="-1" eSegment="0" eOffset="9"/></location></quotation>
      </layer>
    </document>
  </documents>
  <tags>
    <tag guid="t-trust" name="Work: trust, mostly"/>
    <tag guid="t-cost" name="cost"/>
    <tag guid="t-delay" name="delay"/>
  </tags>
  <links>
    <tagQuotLink source_guid="t-trust" target_guid="q1"/>
    <tagQuotLink source_guid="t-cost" target_guid="q1"/>
    <tagQuotLink source_guid="t-delay" target_guid="q3"/>
    <tagQuotLink source_guid="t-cost" target_guid="q4"/>
    <tagQuotLink source_guid="t-delay" target_guid="q4"/>
  </links>
</storedHU>
"""

EXPECTED = [
    ("P01", ["Work: trust, mostly", "cost"]),
    ("P01", ["delay"]),
    ("P02", ["cost", "delay"]),
]
TEXTS = ["Trust matters.", "Cost is high.\nDelays", "Interview"]


def content(paragraphs, length=None, zero=0, extra=b"", offsets=None):
    body = "".join(p + PS for p in paragraphs).encode("utf-16-le")
    starts, pos = [], 0
    for p in paragraphs:
        starts.append(pos)
        pos += len(p) + 1
    table = struct.pack("<III", pos if length is None else length, zero, len(starts))
    table += b"".join(struct.pack("<II8x", k, s) for k, s in enumerate(starts)) + extra
    end = 112 + len(body) + len(table)
    a = [112, 112, 112 + len(body), end] + [end] * 8
    if offsets:
        a = offsets(a)
    return struct.pack("<16x12Q", *a) + body + table


CONTENTS = {"c1": content(["Trust matters.", "Cost is high.", "Delays happen."]), "c2": content(["Interview text here."])}


def atlasti(aprx=APRX, files=None, name="project.aprx"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if aprx is not None:
            z.writestr(name, aprx)
        for folder, blob in (CONTENTS if files is None else files).items():
            z.writestr(f"contents/{folder}/content", blob)
    return buf.getvalue()


def r(old, new):
    return APRX.replace(old, new, 1)


def test_parse_atlasti():
    assert parse_atlasti(atlasti()) == (EXPECTED, TEXTS, [])


def test_load_data(tmp_path):
    path = tmp_path / "project.atlasti"
    path.write_bytes(atlasti())
    assert load_data(path) == (EXPECTED, TEXTS, [])


def test_namespaced_aprx():
    aprx = r('<storedHU name="demo"', '<storedHU xmlns="urn:example" name="demo"')
    assert parse_atlasti(atlasti(aprx)) == (EXPECTED, TEXTS, [])


def test_unused_content_is_not_checked():
    files = {**CONTENTS, "cnt_extra_796": b"not the documented layout"}
    assert parse_atlasti(atlasti(files=files)) == (EXPECTED, TEXTS, [])


def test_unused_content_fields_are_not_checked():
    c2 = content(["Interview text here."], length=99, zero=5, extra=b"\0" * 4)
    assert parse_atlasti(atlasti(files={**CONTENTS, "c2": c2})) == (EXPECTED, TEXTS, [])


@pytest.mark.parametrize("data, message", [
    (b"participant,codes\nP01,a|b\n", "choose an .atlasti"),
    (atlasti(None), "no project.aprx"),
    (atlasti(name="sub/project.aprx"), "no project.aprx"),
    (atlasti("<storedHU"), "not valid XML"),
    (atlasti("<project/>"), "no <storedHU>"),
    (atlasti(r("<tags>", "<tags/><tags>")), "exactly one <tags>, found 2"),
    (atlasti(APRX.split("<links>")[0] + "</storedHU>"), "exactly one <links>, found 0"),
    (atlasti(APRX.split("<documents>")[0] + "<tags/><links/></storedHU>"), "exactly one <documents>, found 0"),
    (atlasti(APRX.replace('source_guid="t-', 'source_guid="x-')), "no coded quotations"),
])
def test_errors(data, message):
    with pytest.raises(ValueError, match=message):
        parse_atlasti(data)


WARNINGS = [
    (r('version="23.2.100"', 'version="24.0.0"'), "version isn't 23.2.100, so ccg may misread it (24.0.0)"),
    (r(' version="23.2.100"', ''), "version isn't 23.2.100, so ccg may misread it (no version)"),
    (r("<document ", "<folder/><document "), "Unknown <folder> inside <documents>, ignored"),
    (r("<layer>", "<memo/><layer>"), "Unknown <memo> inside <document>, ignored"),
    (r('<quotation guid="q2"/>', '<quote guid="q2"/>'), "Unknown <quote> inside <layer>, ignored"),
    (r('<tag guid="t-delay"', '<group/><tag guid="t-delay"'), "Unknown <group> inside <tags>, ignored"),
    (r("<tagQuotLink", "<tagTagLink/><tagQuotLink"), "Unknown <tagTagLink> inside <links>, ignored"),
    (r('<document name="P02" medium="m2">', '<document medium="m2">'), "<document> without name, skipped"),
    (r('<quotation guid="q2"/>', '<quotation/>'), "<quotation> without guid, skipped"),
    (r('<tag guid="t-delay" name="delay"/>', '<tag guid="t-delay"/>'), "<tag> without name, skipped (t-delay)"),
    (r('<tag guid="t-delay" name="delay"/>', '<tag guid=" " name="delay"/>'), "<tag> without guid, skipped"),
    (r('source_guid="t-delay" target_guid="q3"', 'target_guid="q3"'), "<tagQuotLink> without source_guid, skipped"),
    (r('source_guid="t-delay" target_guid="q3"', 'source_guid="t-delay"'), "<tagQuotLink> without target_guid, skipped"),
    (r('guid="t-delay"', 'guid="t-cost"'), "Two codes share a guid, first kept (t-cost)"),
    (r('name="delay"', 'name="cost"'), "Two codes share a name and are merged (cost)"),
    (r('<quotation guid="q2"/>', '<quotation guid="q1"/>'), "Two quotations share a guid, first kept (q1)"),
    (r('<quotation guid="q2"/>', '<quotation guid="t-cost"/>'), "A quotation has the same guid as a code, skipped (t-cost)"),
    (r('name="P02"', 'name="P01"'), "Two documents share a name and count as one participant (P01)"),
    (r('source_guid="t-delay" target_guid="q3"', 'source_guid="t-gone" target_guid="q3"'),
     "Link to a code that isn't in the project, skipped (t-gone)"),
    (r('source_guid="t-delay" target_guid="q3"', 'source_guid="t-delay" target_guid="q9"'),
     "Link to a quotation that isn't in the project, skipped (q9)"),
    (r('source_guid="t-delay" target_guid="q3"', 'source_guid="q3" target_guid="t-delay"'),
     "Link looks reversed (quotation to code), skipped (q3 to t-delay)"),
    (r("</links>", '<tagQuotLink source_guid="t-cost" target_guid="q1"/></links>'),
     "Code linked to the same quotation twice (cost on q1)"),
]


@pytest.mark.parametrize("aprx, expected", WARNINGS, ids=[w[1] for w in WARNINGS])
def test_warnings(aprx, expected):
    records, _, warnings = parse_atlasti(atlasti(aprx))
    assert records
    assert any(expected in w for w in warnings), warnings


Q4_SPAN = 'sSegment="0" sOffset="-1" eSegment="0" eOffset="9"'

TEXT_FAILURES = [
    (APRX, {**CONTENTS, "c2": b"short"}, "Content file header is too short"),
    (APRX, {**CONTENTS, "c2": content(["Interview text here."], offsets=lambda a: a[:3] + [a[3] + 50] + a[4:])},
     "Content file section offsets don't fit the file"),
    (APRX, {**CONTENTS, "c2": content(["Interview text here."], offsets=lambda a: a[:3] + [a[3] - 4] + a[4:])},
     "segment map is too short for its segment count"),
    (APRX, {"c1": CONTENTS["c1"]}, "Content file missing from the archive"),
    (r('medium="m2"', 'medium="m9"'), None, "Document refers to a medium that isn't in the project"),
    (r(' medium="m2"', ''), None, "<document> without medium, quote text unavailable"),
    (r(Q4_SPAN, 'sSegment="5" sOffset="0" eSegment="0" eOffset="9"'), None, "refers to a segment that isn't in the text"),
    (r(Q4_SPAN, 'sSegment="0" sOffset="0" eSegment="0" eOffset="99"'), None, "offset is beyond the end of its segment"),
    (r(Q4_SPAN, 'sSegment="0" sOffset="5" eSegment="0" eOffset="2"'), None, "starts after it ends"),
    (r(Q4_SPAN, 'sSegment="0" sOffset="x" eSegment="0" eOffset="9"'), None, "isn't four integers"),
    (r(Q4_SPAN, 'sSegment="-1" sOffset="0" eSegment="0" eOffset="9"'), None, "has a negative number"),
    (r("<location><segmentedTextLoc " + Q4_SPAN + "/></location>", ""), None, "without exactly one <location>"),
]


@pytest.mark.parametrize("aprx, files, expected", TEXT_FAILURES, ids=[w[2] for w in TEXT_FAILURES])
def test_text_failures(aprx, files, expected):
    records, texts, warnings = parse_atlasti(atlasti(aprx, files))
    assert records == EXPECTED
    assert texts == TEXTS[:2] + [None]
    assert any(expected in w for w in warnings), warnings


def test_missing_media_leaves_all_text_unavailable():
    aprx = APRX.split("<media>")[0] + APRX.split("</media>")[1]
    records, texts, warnings = parse_atlasti(atlasti(aprx))
    assert records == EXPECTED
    assert texts == [None, None, None]
    assert any("exactly one <media>" in w for w in warnings)


def test_warnings_are_grouped():
    aprx = r("</links>", '<tagQuotLink source_guid="t-a" target_guid="q1"/><tagQuotLink source_guid="t-b" target_guid="q1"/></links>')
    _, _, warnings = parse_atlasti(atlasti(aprx))
    assert warnings == ["Link to a code that isn't in the project, skipped (2×, e.g. t-a)"]


def test_bad_links_are_skipped():
    aprx = r('source_guid="t-delay" target_guid="q3"', 'source_guid="t-gone" target_guid="q3"')
    records, texts, _ = parse_atlasti(atlasti(aprx))
    assert records == [EXPECTED[0], EXPECTED[2]]
    assert texts == [TEXTS[0], TEXTS[2]]


def test_negative_offsets_mean_the_segment_start():
    aprx = r('sSegment="1" sOffset="0" eSegment="2" eOffset="6"', 'sSegment="1" sOffset="-3" eSegment="2" eOffset="-2"')
    _, texts, warnings = parse_atlasti(atlasti(aprx))
    assert texts[1] == "Cost is high."
    assert warnings == []


def test_quote_list():
    records, texts, _ = parse_atlasti(atlasti())
    codes = ["Work: trust, mostly", "cost", "delay"]
    assert quote_list(records, texts, codes) == [
        {"p": "P01", "c": [0, 1], "t": "Trust matters."},
        {"p": "P01", "c": [2], "t": "Cost is high.\nDelays"},
        {"p": "P02", "c": [1, 2], "t": "Interview"},
    ]


def test_compute_runs():
    from ccg.build import compute

    records, _, _ = parse_atlasti(atlasti())
    result = compute(records, 50, 0, progress=lambda *x: None)
    assert result["meta"] == {"n_quotes": 3, "n_participants": 2, "seed": 0}
    assert [c["id"] for c in result["codes"]] == ["Work: trust, mostly", "cost", "delay"]
