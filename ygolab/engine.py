"""Thin ctypes wrapper around ocgcore, the rules engine of EDOPro."""
import ctypes as C
import struct
import platform
import sys
from functools import cache

from . import ignis
from .paths import DELTA, SCRIPTS

DECK, HAND, MZONE, SZONE, GRAVE, REMOVED, EXTRA, OVERLAY = 1, 2, 4, 8, 16, 32, 64, 128
FACEUP_ATTACK, FACEDOWN_DEFENSE, FACEDOWN = 1, 8, 10
END, AWAITING, CONTINUE = 0, 1, 2

# Master Rule 5 plus "do not really shuffle", so a line always sees the same deck order.
PSEUDO_SHUFFLE = 0x10
FLAGS = 0x800 | 0x2000 | 0x4000 | 0x8000 | 0x20000 | PSEUDO_SHUFFLE

VERSION = (11, 0)


class CardData(C.Structure):
    _fields_ = [
        ("code", C.c_uint32), ("alias", C.c_uint32), ("setcodes", C.POINTER(C.c_uint16)), ("type", C.c_uint32),
        ("level", C.c_uint32), ("attribute", C.c_uint32), ("race", C.c_uint64), ("attack", C.c_int32),
        ("defense", C.c_int32), ("lscale", C.c_uint32), ("rscale", C.c_uint32), ("link_marker", C.c_uint32),
    ]


class Player(C.Structure):
    _fields_ = [("lp", C.c_uint32), ("hand", C.c_uint32), ("draw", C.c_uint32)]


DATA_READER = C.CFUNCTYPE(None, C.c_void_p, C.c_uint32, C.POINTER(CardData))
READER_DONE = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(CardData))
SCRIPT_READER = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_char_p)
LOG_HANDLER = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_int)


class Options(C.Structure):
    _fields_ = [
        ("seed", C.c_uint64 * 4), ("flags", C.c_uint64), ("team1", Player), ("team2", Player),
        ("card_reader", DATA_READER), ("p1", C.c_void_p), ("script_reader", SCRIPT_READER), ("p2", C.c_void_p),
        ("log", LOG_HANDLER), ("p3", C.c_void_p), ("done", READER_DONE), ("p4", C.c_void_p),
        ("unsafe", C.c_uint8),
    ]


class NewCard(C.Structure):
    _fields_ = [
        ("team", C.c_uint8), ("duelist", C.c_uint8), ("code", C.c_uint32), ("con", C.c_uint8),
        ("loc", C.c_uint32), ("seq", C.c_uint32), ("pos", C.c_uint32),
    ]


class QueryInfo(C.Structure):
    _fields_ = [("flags", C.c_uint32), ("con", C.c_uint8), ("loc", C.c_uint32), ("seq", C.c_uint32), ("oseq", C.c_uint32)]


def library():
    if sys.platform == "darwin":
        name = "libocgcore.dylib"
    else:
        name = "libocgcore.aarch64.so" if platform.machine() == "aarch64" else "libocgcore.so"
    lib = C.CDLL(str(DELTA / "bin" / name))
    major, minor = C.c_int(), C.c_int()
    lib.OCG_GetVersion(C.byref(major), C.byref(minor))
    if major.value != VERSION[0]:
        raise RuntimeError(f"ocgcore API {major.value}.{minor.value} found, this wrapper was written for {VERSION[0]}.x")
    lib.OCG_DuelGetMessage.restype = C.c_void_p
    lib.OCG_DuelQueryLocation.restype = lib.OCG_DuelQueryField.restype = C.c_void_p
    for f in ("OCG_DestroyDuel", "OCG_StartDuel", "OCG_DuelProcess"):
        getattr(lib, f).argtypes = [C.c_void_p]
    lib.OCG_DuelNewCard.argtypes = [C.c_void_p, C.POINTER(NewCard)]
    lib.OCG_DuelGetMessage.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    lib.OCG_DuelSetResponse.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32]
    lib.OCG_LoadScript.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32, C.c_char_p]
    lib.OCG_DuelQueryLocation.argtypes = [C.c_void_p, C.POINTER(C.c_uint32), C.POINTER(QueryInfo)]
    lib.OCG_DuelQueryField.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    return lib


@cache
def source(name):
    """Text of a card script, or None."""
    for folder in ("", "official", "pre-release", "unofficial", "goat", "pre-errata"):
        f = SCRIPTS / folder / name
        if f.exists():
            return f.read_bytes()


class Duel:
    def __init__(self, decks, seed=(1, 2, 3, 4), lp=8000, hand=5, draw=1, flags=FLAGS, script=None):
        """decks: per player (main, extra) as passcodes, in the order the engine gets them (last = top).

        script: Lua text that builds the board instead, like a puzzle in EDOPro."""
        self.lib = library()
        self.errors, self.printed = [], []
        self._keep = {}
        opt = Options()
        opt.seed[:] = seed
        opt.flags = flags
        opt.team1 = opt.team2 = Player(lp, hand, draw)
        # keep references, otherwise the callbacks are garbage collected
        self._cb = (DATA_READER(self._read_card), SCRIPT_READER(self._read_script), LOG_HANDLER(self._log), READER_DONE(lambda *_: None))
        opt.card_reader, opt.script_reader, opt.log, opt.done = self._cb
        opt.unsafe = 1
        self.ptr = C.c_void_p()
        status = self.lib.OCG_CreateDuel(C.byref(self.ptr), C.byref(opt))
        if status:
            raise RuntimeError(f"OCG_CreateDuel failed with status {status}")
        for s in ("constant.lua", "utility.lua"):
            self._load(self.ptr, s)
        for team, (main, extra) in enumerate(decks):
            for loc, codes in ((DECK, main), (EXTRA, extra)):
                for code in codes:
                    self.lib.OCG_DuelNewCard(self.ptr, C.byref(NewCard(team, 0, code, team, loc, 0, FACEDOWN_DEFENSE)))
        if script:
            data = script.encode()
            self.lib.OCG_LoadScript(self.ptr, data, len(data), b"scene.lua")
        self.lib.OCG_StartDuel(self.ptr)

    def close(self):
        if self.ptr:
            self.lib.OCG_DestroyDuel(self.ptr)
            self.ptr = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read_card(self, _, code, out):
        c = ignis.cards().get(code)
        d = out.contents
        d.code = code
        if not c:
            return
        sets = [s for i in range(4) if (s := (c["setcode"] >> (16 * i)) & 0xFFFF)] + [0]
        arr = self._keep.setdefault(code, (C.c_uint16 * len(sets))(*sets))
        d.setcodes = C.cast(arr, C.POINTER(C.c_uint16))
        d.alias, d.type, d.attribute, d.race = c["alias"], c["type"], c["attribute"], c["race"]
        d.attack, d.defense = c["atk"], c["defense"]
        lv = c["level"]
        d.level, d.lscale, d.rscale = lv & 0xFF, (lv >> 24) & 0xFF, (lv >> 16) & 0xFF
        if c["type"] & ignis.TYPE_LINK:
            d.link_marker, d.defense = c["defense"], 0

    def _load(self, ptr, name):
        data = source(name)
        return self.lib.OCG_LoadScript(ptr, data, len(data), name.encode()) if data else 0

    def _read_script(self, _, ptr, name):
        return self._load(ptr, name.decode())

    def _log(self, _, text, kind):
        if kind == 0:
            self.errors.append(text.decode(errors="replace"))
        elif kind == 1:
            self.printed.append(text.decode(errors="replace"))

    def process(self):
        return self.lib.OCG_DuelProcess(self.ptr)

    def messages(self):
        n = C.c_uint32()
        p = self.lib.OCG_DuelGetMessage(self.ptr, C.byref(n))
        buf = C.string_at(p, n.value) if n.value else b""
        pos = 0
        while pos < len(buf):
            (size,) = struct.unpack_from("<I", buf, pos)
            yield buf[pos + 4], buf[pos + 5 : pos + 4 + size]
            pos += 4 + size

    def respond(self, data):
        self.lib.OCG_DuelSetResponse(self.ptr, data, len(data))

    def lp(self):
        n = C.c_uint32()
        buf = C.string_at(self.lib.OCG_DuelQueryField(self.ptr, C.byref(n)), n.value)
        out, pos = [], 4
        for _ in (0, 1):
            out.append(struct.unpack_from("<I", buf, pos)[0])
            pos += 4
            for _ in range(7 + 8):  # used zones have a position and the number of materials
                pos += 6 if buf[pos] else 1
            pos += 6 * 4
        return out

    def query(self, player, loc, stats=False):
        """[(code, position, [material codes])] or None for an empty zone. With stats also the current ATK and DEF."""
        n = C.c_uint32()
        info = QueryInfo(0x1 | 0x2 | 0x10000 | (0x300 if stats else 0), player, loc, 0, 0)
        p = self.lib.OCG_DuelQueryLocation(self.ptr, C.byref(n), C.byref(info))
        buf = C.string_at(p, n.value)
        pos, out = 4, []
        while pos < len(buf):
            (size,) = struct.unpack_from("<H", buf, pos)
            if not size:
                out.append(None)
                pos += 2
                continue
            code = position = atk = defense = 0
            mats = []
            while True:
                size, flag = struct.unpack_from("<HI", buf, pos)
                body = buf[pos + 6 : pos + 2 + size]
                pos += 2 + size
                if flag == 0x1:
                    (code,) = struct.unpack("<I", body)
                elif flag == 0x2:
                    (position,) = struct.unpack("<I", body)
                elif flag == 0x100:
                    (atk,) = struct.unpack("<i", body)
                elif flag == 0x200:
                    (defense,) = struct.unpack("<i", body)
                elif flag == 0x10000:
                    mats = list(struct.unpack(f"<{len(body) // 4}I", body))[1:]
                elif flag == 0x80000000:
                    break
            out.append((code, position, mats, atk, defense) if stats else (code, position, mats))
        return out
