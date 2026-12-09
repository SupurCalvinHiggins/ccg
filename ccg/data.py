"""Input data. Each record is one quote: (participant_id, [codes])."""

import io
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


def load_data(path) -> tuple[list[Record], list[str]]:
    """Read an ATLAS.ti project export (.atlasti)."""
    with open(path, "rb") as f:
        return parse_atlasti(f.read())


def parse_atlasti(data: bytes) -> tuple[list[Record], list[str]]:
    """One record per coded quotation: (document name, names of its codes), plus warnings."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Not an ATLAS.ti project: choose an .atlasti export")
    with archive:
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

    quotes, doc_names = {}, set()
    for doc in children(documents, "document"):
        name = need(doc, "name")
        if not name:
            continue
        if name in doc_names:
            warn("Two documents share a name and count as one participant", name)
        doc_names.add(name)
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
                quotes[guid] = (name, [])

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

    records = [(doc, names) for doc, names in quotes.values() if names]
    if not records:
        raise ValueError("The project has no coded quotations")
    return records, warn.lines()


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
