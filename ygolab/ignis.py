"""Card data in the format of the EDOPro engine."""
import sqlite3
from functools import cache

from .paths import CDB, DELTA, DIST

TYPE_LINK = 0x4000000
TYPE_EXTRA = 0x40 | 0x2000 | 0x800000 | TYPE_LINK  # Fusion, Synchro, Xyz, Link


@cache
def cards():
    """{passcode: row}. Later files win, so pre-release data can be replaced by released data."""
    out = {}
    files = sorted(CDB.glob("prerelease-*.cdb")) + sorted(CDB.glob("release-*.cdb")) + [CDB / "cards.cdb"]
    # old versions of cards for Goat Format, for example "Sangan (GOAT)"
    old = [CDB / "goat-entries.cdb", CDB / "cards-unofficial.cdb"]
    strs = ",".join(f"t.str{i}" for i in range(1, 17))
    for f in old + files:
        if "rush" in f.name:
            continue
        db = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        for r in db.execute(
            f"select d.id,d.alias,d.setcode,d.type,d.atk,d.def,d.level,d.race,d.attribute,t.name,t.desc,{strs} "
            "from datas d join texts t using(id)" + (" where d.ot = 8" if f in old else "")
        ):
            out[r[0]] = dict(
                id=r[0], alias=r[1], setcode=r[2] & 0xFFFFFFFFFFFFFFFF, type=r[3], atk=r[4], defense=r[5],
                level=r[6], race=r[7], attribute=r[8], name=r[9], desc=r[10], strs=r[11:],
            )
        db.close()
    return out


@cache
def by_name():
    out = {}
    for c in cards().values():
        key = c["name"].lower()
        # alternative artworks point to the original with a nearby id
        if key not in out or not c["alias"]:
            out[key] = c["id"]
    return out


@cache
def system_strings():
    out = {}
    for f in (DIST / "config" / "strings.conf", DELTA / "strings.conf"):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("!system "):
                _, n, text = line.split(" ", 2)
                out[int(n)] = text
    return out


def name(code):
    c = cards().get(code)
    return c["name"] if c else f"#{code}"


def describe(desc):
    """Text of an effect description id."""
    code, idx = desc >> 20, desc & 0xFFFFF
    if not code:
        return system_strings().get(desc, f"text {desc}")
    c = cards().get(code)
    return (c["strs"][idx] or "") if c and idx < 16 else ""


def find(card_name, passcode=None):
    """Passcode the engine knows, or None. Pre-release cards have their own codes, so names win."""
    if passcode in cards():
        return passcode
    key = card_name.lower()
    names = by_name()
    return names.get(key) or names.get(key.replace("plus minus", "±"))
