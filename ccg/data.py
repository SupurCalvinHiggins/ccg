"""Input data. Each record is one quote: (participant_id, [codes])."""

import io
import struct
import zipfile
import xml.etree.ElementTree as ET

import numpy as np

Record = tuple[str, list[str]]

PLANTED = {
    "quote_pair": ("code_00", "code_01"),
    "participant_pair": ("code_02", "code_03"),
}

N_CODES = 100
THEMES = [list(range(10 + 8 * t, 18 + 8 * t)) for t in range(5)]


VERSION = "23.2.100"
SECTIONS = struct.Struct("<24x3Q")
SEGMENT_MAP = struct.Struct("<III")
SEGMENT = struct.Struct("<II8x")
LOCATION = ("sSegment", "sOffset", "eSegment", "eOffset")


class Warnings:
    def __init__(self):
        self.kinds = {}

    def __call__(self, kind, example=""):
        n, first = self.kinds.get(kind, (0, example))
        self.kinds[kind] = (n + 1, first)

    def lines(self) -> list[str]:
        out = []
        for kind, (n, example) in self.kinds.items():
            if n > 1:
                detail = f"{n}×, e.g. {example}" if example else f"{n}×"
            else:
                detail = example
            out.append(f"{kind} ({detail})" if detail else kind)
        return out


def load_data(path) -> tuple[list[Record], list[str | None], list[str]]:
    """Read an ATLAS.ti project export (.atlasti)."""
    with open(path, "rb") as f:
        return parse_atlasti(f.read())


def parse_atlasti(data: bytes) -> tuple[list[Record], list[str | None], list[str]]:
    """One record per coded quotation: (document name, names of its codes), its text (or None), and warnings."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Not an ATLAS.ti project: choose an .atlasti export")
    with archive:
        return read_project(archive)


def read_project(archive) -> tuple[list[Record], list[str | None], list[str]]:
    try:
        aprx = archive.read("project.aprx")
    except KeyError:
        raise ValueError("Not an ATLAS.ti project: no project.aprx inside")
    try:
        root = ET.fromstring(aprx)
    except ET.ParseError as e:
        raise ValueError(f"project.aprx is not valid XML ({e})")

    ns = root.tag[: root.tag.index("}") + 1] if root.tag.startswith("{") else ""
    if root.tag != ns + "storedHU":
        raise ValueError("Not an ATLAS.ti project: project.aprx has no <storedHU>")
    warn = Warnings()
    local = lambda el: el.tag[len(ns):] if el.tag.startswith(ns) else el.tag

    def one(name):
        found = root.findall(ns + name)
        if len(found) != 1:
            raise ValueError(f"project.aprx must have exactly one <{name}>, found {len(found)}")
        return found[0]

    def children(parent, expected):
        for el in parent:
            if local(el) == expected:
                yield el
            else:
                warn(f"Unknown <{local(el)}> inside <{local(parent)}>, ignored")

    def need(el, attr):
        value = el.get(attr)
        if value is None or not value.strip():
            warn(f"<{local(el)}> without {attr}, skipped", el.get("guid") or el.get("name") or "")
            return None
        return value

    version = root.get("version")
    if version != VERSION:
        warn(f"project.aprx version isn't {VERSION}, so ccg may misread it", version or "no version")
    documents, tags, links = one("documents"), one("tags"), one("links")

    codes, code_names = {}, set()
    for tag in children(tags, "tag"):
        guid, name = need(tag, "guid"), need(tag, "name")
        if not (guid and name):
            continue
        if guid in codes:
            warn("Two codes share a guid, first kept", guid)
            continue
        if name in code_names:
            warn("Two codes share a name and are merged", name)
        code_names.add(name)
        codes[guid] = name

    media_elements = root.findall(ns + "media")
    media = {}
    if len(media_elements) != 1:
        warn("project.aprx doesn't have exactly one <media>, so quote text is unavailable", f"{len(media_elements)} found")
    else:
        for medium in children(media_elements[0], "medium"):
            guid, content = need(medium, "guid"), need(medium, "content")
            if not (guid and content):
                continue
            if guid in media:
                warn("Two media share a guid, first kept", guid)
                continue
            media[guid] = content

    contents = {}

    def content_of(guid):
        if guid not in contents:
            path = f"contents/{media[guid]}/content"
            try:
                blob = archive.read(path)
            except KeyError:
                warn("Content file missing from the archive, quote text unavailable", path)
                contents[guid] = None
            else:
                contents[guid] = parse_content(blob, path, warn)
        return contents[guid]

    def text_of(quote, guid, content):
        locations = [el for el in quote if local(el) == "location"]
        if len(locations) != 1:
            return warn("Quotation without exactly one <location>, text unavailable", guid)
        spans = [el for el in locations[0] if local(el) == "segmentedTextLoc"]
        if len(spans) != 1:
            return warn("Quotation location without exactly one <segmentedTextLoc>, text unavailable", guid)
        try:
            s, so, e, eo = (int(spans[0].get(k)) for k in LOCATION)
        except (TypeError, ValueError):
            return warn("Quotation location isn't four integers, text unavailable", guid)
        if s < 0 or e < 0:
            return warn("Quotation location has a negative number, text unavailable", guid)
        raw, segments = content
        if s not in segments or e not in segments:
            return warn("Quotation location refers to a segment that isn't in the text, text unavailable", guid)
        so, eo = max(so, 0), max(eo, 0)
        if so > segments[s][1] or eo > segments[e][1]:
            return warn("Quotation location offset is beyond the end of its segment, text unavailable", guid)
        start, end = segments[s][0] + so, segments[e][0] + eo
        if start > end:
            return warn("Quotation location starts after it ends, text unavailable", guid)
        return raw[2 * start:2 * end].decode("utf-16-le", errors="replace").replace("\u2029", "\n").strip()

    quotes, doc_names = {}, set()
    for doc in children(documents, "document"):
        name = need(doc, "name")
        if not name:
            continue
        if name in doc_names:
            warn("Two documents share a name and count as one participant", name)
        doc_names.add(name)
        content = None
        if len(media_elements) == 1:
            medium = doc.get("medium")
            if not medium:
                warn("<document> without medium, quote text unavailable", name)
            elif medium not in media:
                warn("Document refers to a medium that isn't in the project, quote text unavailable", name)
            else:
                content = content_of(medium)
        for layer in children(doc, "layer"):
            for quote in children(layer, "quotation"):
                guid = need(quote, "guid")
                if not guid:
                    continue
                if guid in quotes:
                    warn("Two quotations share a guid, first kept", guid)
                    continue
                if guid in codes:
                    warn("A quotation has the same guid as a code, skipped", guid)
                    continue
                quotes[guid] = (name, [], quote, content)

    linked = set()
    for link in children(links, "tagQuotLink"):
        code, quote = need(link, "source_guid"), need(link, "target_guid")
        if not (code and quote):
            continue
        if code in quotes and quote in codes:
            warn("Link looks reversed (quotation to code), skipped", f"{code} to {quote}")
            continue
        if code not in codes:
            warn("Link to a code that isn't in the project, skipped", code)
            continue
        if quote not in quotes:
            warn("Link to a quotation that isn't in the project, skipped", quote)
            continue
        if (code, quote) in linked:
            warn("Code linked to the same quotation twice", f"{codes[code]} on {quote}")
            continue
        linked.add((code, quote))
        if codes[code] not in quotes[quote][1]:
            quotes[quote][1].append(codes[code])

    coded = [(guid, q) for guid, q in quotes.items() if q[1]]
    if not coded:
        raise ValueError("The project has no coded quotations")
    records = [(doc, names) for _, (doc, names, _, _) in coded]
    texts = [text_of(quote, guid, content) if content else None for guid, (_, _, quote, content) in coded]
    return records, texts, warn.lines()


def parse_content(blob: bytes, path: str, warn):
    """(UTF-16LE text bytes, {segment id: (start, length)}) or None, with lengths in UTF-16 units."""
    if len(blob) < SECTIONS.size:
        return warn("Content file header is too short, quote text unavailable", path)
    text_start, map_start, map_end = SECTIONS.unpack_from(blob)
    if not text_start <= map_start <= map_end <= len(blob):
        return warn("Content file section offsets don't fit the file, quote text unavailable", path)
    raw = blob[text_start:map_start]
    units = len(raw) // 2
    table = blob[map_start:map_end]
    if len(table) < SEGMENT_MAP.size:
        return warn("Content file segment map is too short, quote text unavailable", path)
    _, _, n = SEGMENT_MAP.unpack_from(table)
    if len(table) < SEGMENT_MAP.size + SEGMENT.size * n:
        return warn("Content file segment map is too short for its segment count, quote text unavailable", path)
    rows = [SEGMENT.unpack_from(table, SEGMENT_MAP.size + SEGMENT.size * k) for k in range(n)]
    starts = [start for _, start in rows]
    if any(x > y for x, y in zip(starts, starts[1:])) or any(x > units for x in starts):
        return warn("Content file segment starts are out of order or beyond the text, quote text unavailable", path)
    segments = {sid: (start, end - start) for (sid, start), end in zip(rows, starts[1:] + [units])}
    if len(segments) != n:
        return warn("Content file has repeated segment ids, quote text unavailable", path)
    return raw, segments


def make_fake_data(seed: int = 0, structured: bool = True) -> list[Record]:
    """~40 participants, 100 codes, ~1.5K quotes with planted structure.

    With structured=False every code is drawn independently by frequency,
    which gives a no-signal dataset for calibration checks.
    """
    rng = np.random.default_rng(seed)
    names = [f"code_{i:02d}" for i in range(N_CODES)]
    zipf = 1.0 / np.arange(1, N_CODES + 1) ** 0.8
    background = np.arange(4, N_CODES)
    bg_w = zipf[: len(background)] / zipf[: len(background)].sum()
    all_w = zipf / zipf.sum()

    n_people = 40
    group = set(rng.choice(n_people, size=10, replace=False))
    records = []
    for p in range(n_people):
        pid = f"P{p:02d}"
        for _ in range(rng.integers(15, 61)):
            k = rng.choice([1, 2, 3, 4], p=[0.3, 0.35, 0.25, 0.1])
            if not structured:
                codes = set(rng.choice(N_CODES, size=k, replace=False, p=all_w))
            else:
                if rng.random() < 0.5:
                    theme = THEMES[rng.integers(len(THEMES))]
                    codes = set(rng.choice(theme, size=k, replace=False))
                else:
                    codes = set(rng.choice(background, size=k, replace=False, p=bg_w))
                if rng.random() < 0.05:
                    codes.add(0)
                    if rng.random() < 0.7:
                        codes.add(1)
                elif rng.random() < 0.02:
                    codes.add(1)
                if rng.random() < (0.08 if p in group else 0.001):
                    codes.add(2 if rng.random() < 0.5 else 3)
            records.append((pid, [names[c] for c in sorted(codes)]))
    return records
