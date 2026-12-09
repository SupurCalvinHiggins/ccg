import io
import zipfile

import pytest

from ccg.data import load_data, parse_atlasti

APRX = """<?xml version="1.0" encoding="utf-8"?>
<storedHU name="demo" version="23.2.100">
  <documents>
    <document name="P01">
      <layer>
        <quotation guid="q1"/>
        <quotation guid="q2"/>
        <quotation guid="q3"/>
      </layer>
    </document>
    <document name="P02">
      <layer>
        <quotation guid="q4"/>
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


def atlasti(aprx=APRX, files=None, name="project.aprx"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if aprx is not None:
            z.writestr(name, aprx)
        for path, blob in (files or {}).items():
            z.writestr(path, blob)
    return buf.getvalue()


def r(old, new):
    return APRX.replace(old, new, 1)


def test_parse_atlasti():
    assert parse_atlasti(atlasti()) == (EXPECTED, [])


def test_load_data(tmp_path):
    path = tmp_path / "project.atlasti"
    path.write_bytes(atlasti())
    assert load_data(path) == (EXPECTED, [])


def test_namespaced_aprx():
    aprx = r('<storedHU name="demo"', '<storedHU xmlns="urn:example" name="demo"')
    assert parse_atlasti(atlasti(aprx)) == (EXPECTED, [])


def test_unused_parts_are_not_checked():
    aprx = r("<documents>", """<media>
    <medium guid="m1" name="P01.docx" content="c1"/>
    <medium guid="m2"/>
  </media>
  <documents>""")
    aprx = aprx.replace('<document name="P01">', '<document name="P01" medium="m9">')
    aprx = aprx.replace('<quotation guid="q1"/>', """<quotation guid="q1">
          <comment>a coder's note</comment>
          <location><segmentedTextLoc sSegment="0" sOffset="-1" eSegment="0" eOffset="5"/></location>
          <location/>
        </quotation>""")
    files = {"contents/c1/content": b"not the documented layout", "contents/cnt_extra_796/content": b""}
    assert parse_atlasti(atlasti(aprx, files)) == (EXPECTED, [])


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
    (r('<document name="P02">', '<document>'), "<document> without name, skipped"),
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
    records, warnings = parse_atlasti(atlasti(aprx))
    assert records
    assert any(expected in w for w in warnings), warnings


def test_warnings_are_grouped():
    aprx = r("</links>", '<tagQuotLink source_guid="t-a" target_guid="q1"/><tagQuotLink source_guid="t-b" target_guid="q1"/></links>')
    _, warnings = parse_atlasti(atlasti(aprx))
    assert warnings == ["Link to a code that isn't in the project, skipped (2×, e.g. t-a)"]


def test_bad_links_are_skipped():
    aprx = r('source_guid="t-delay" target_guid="q3"', 'source_guid="t-gone" target_guid="q3"')
    records, _ = parse_atlasti(atlasti(aprx))
    assert records == [EXPECTED[0], EXPECTED[2]]


def test_compute_runs():
    from ccg.build import compute

    records, _ = parse_atlasti(atlasti())
    result = compute(records, 50, 0, progress=lambda *x: None)
    assert result["meta"] == {"n_quotes": 3, "n_participants": 2, "seed": 0}
    assert [c["id"] for c in result["codes"]] == ["Work: trust, mostly", "cost", "delay"]
