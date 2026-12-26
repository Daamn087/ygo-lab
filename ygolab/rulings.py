"""Rulings from the OCG database (db.ygoresources.com) plus our own notes in rulings/.

The site asks to fetch only what is needed and to cache it, so nothing is downloaded in bulk.
"""
import json
import re

from . import carddb
from .paths import RULINGS, RULINGS_CACHE

BASE = "https://db.ygoresources.com/"
LABEL = "OCG only: written for the Japanese game. Usually the same in the TCG, but not binding. The head judge decides."


def _load(name, default):
    f = RULINGS_CACHE / name
    return json.loads(f.read_text()) if f.exists() else default


def _get(path):
    f = RULINGS_CACHE / (path.strip("/").replace("/", "_") + ".json")
    if f.exists():
        return json.loads(f.read_text())
    data, headers = carddb.fetch(BASE + path, 30)
    RULINGS_CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    rev = RULINGS_CACHE / "revision"
    if not rev.exists() and headers.get("X-Cache-Revision"):
        rev.write_text(headers["X-Cache-Revision"])
    return json.loads(data)


def refresh():
    """Drops cached files that changed on the site. Returns their paths."""
    rev = RULINGS_CACHE / "revision"
    if not rev.exists():
        return []
    data, headers = carddb.fetch(BASE + f"manifest/{rev.read_text().strip()}", 60)
    changed = []

    def walk(node, prefix):
        for k, v in node.items():
            path = f"{prefix}/{k}" if prefix else k
            if isinstance(v, dict):
                walk(v, path)
            else:
                f = RULINGS_CACHE / (path.replace("/", "_") + ".json")
                if f.exists():
                    f.unlink()
                    changed.append(path)

    walk(json.loads(data) or {}, "")  # null when nothing changed
    if headers.get("X-Cache-Revision"):
        rev.write_text(headers["X-Cache-Revision"])
    return changed


def _ids():
    return _get("data/idx/card/name/en")


def card_id(name):
    idx = _ids()
    for n in (name, name.replace("Plus Minus", "±")):
        if n in idx:
            return idx[n][0]
    low = {k.lower(): v[0] for k, v in idx.items() if v}
    return low.get(name.lower())


def _names():
    out = {}
    for name, ids in _ids().items():
        for i in ids:
            out.setdefault(i, name)
    return out


def _text(raw, names):
    return re.sub(r"<<(\d+)>>", lambda m: f'"{names.get(int(m[1]), m[1])}"', raw or "")


def local(name):
    """Lines of our own notes that name the card."""
    out = []
    for f in sorted(RULINGS.glob("*.md")):
        for line in f.read_text().splitlines():
            if name.lower() in line.lower() and line.startswith("- "):
                out.append(f"{line[2:]} ({f.relative_to(RULINGS.parent)})")
    return out


def report(name, with_card=None, text=None):
    hits = carddb.search_name(name)
    if len(hits) != 1:
        exact = [c["name"] for c in hits[:20]]
        return f"{len(hits)} cards fit: " + "; ".join(exact) if hits else "no such card"
    name = hits[0]["name"]
    out = [f"# {name}"]
    out += ["", "## Our notes", *(f"- {n}" for n in local(name))] if local(name) else []
    cid = card_id(name)
    if cid is None:
        return "\n".join(out + ["", "Not in the OCG rulings database."])
    names = _names()
    data = _get(f"data/card/{cid}")
    out += ["", f"## Konami OCG notes ({LABEL})"]
    effects = data.get("faqData", {}).get("entries", {})
    for number, entries in effects.items():
        for e in entries:
            body = _text(e.get("en") or e.get("ja"), names)
            if not text or text.lower() in body.lower():
                out.append(f"- [effect {number}] {body}" + ("" if e.get("en") else " (Japanese only)"))
    other = None
    if with_card:
        c = carddb.search_name(with_card)
        other = len(c) == 1 and card_id(c[0]["name"])
        if not other:
            return "\n".join(out + ["", f"{with_card!r} does not fit exactly one card with rulings"])
    out += ["", "## OCG questions and answers"]
    shown = 0
    for qid in data.get("qaIndex", []):
        q = _get(f"data/qa/{qid}")
        if other and other not in q.get("cards", []):
            continue
        qa = q.get("qaData", {})
        lang = "en" if "en" in qa else "ja"
        entry = qa.get(lang)
        if not entry:
            continue
        question, answer = (_text(entry.get(k), names) for k in ("question", "answer"))
        if text and text.lower() not in (question + answer).lower():
            continue
        shown += 1
        out += ["", f"### {_text(entry.get('title'), names)}", f"https://db.ygoresources.com/qa#{qid}" + (" (Japanese only)" if lang == "ja" else ""),
                f"Q: {question}", f"A: {answer}"]
        if q.get("notes"):
            out.append(f"Site note: {json.dumps(q['notes'], ensure_ascii=False)}")
    if not shown:
        out.append("None.")
    return "\n".join(out)
