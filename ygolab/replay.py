"""EDOPro replays (.yrp): deck order, seed and every choice. EDOPro plays the duel again from that."""
import struct
import time

from . import engine as E

MAGIC = 0x31707279
CLIENT = 41 | 0 << 8 | E.VERSION[0] << 16 | E.VERSION[1] << 24
SINGLE, LUA64, NEW, FLAGS64, EXTENDED = 0x8, 0x10, 0x20, 0x100, 0x200
SEED = (1, 2, 3, 4)


def name_field(name):
    return name[:19].encode("utf-16-le").ljust(40, b"\0")


def head(flags, size, when, seed):
    return struct.pack("<6I8xQ4Q", MAGIC, CLIENT, flags | LUA64 | NEW | FLAGS64 | EXTENDED, int(when or time.time()), size, 0, 1, *seed)


def build(decks, responses, names=("Player", "Opponent"), when=None, seed=SEED, flags=E.FLAGS):
    out = bytearray()
    for n in names:
        out += struct.pack("<I", 1) + name_field(n)
    out += struct.pack("<IIIQ", 8000, 5, 1, flags)
    for main, extra in decks:
        for part in (main, extra):
            out += struct.pack(f"<I{len(part)}I", len(part), *part)
    out += struct.pack("<I", 0)
    for r in responses:
        out += bytes([len(r)]) + r
    return head(0, len(out), when, seed) + bytes(out)


def build_scene(script, flags, responses, names=("Player", "Opponent"), when=None, seed=SEED):
    """A replay of a puzzle. EDOPro reads the board from the script, a path below its own folder."""
    path = script.encode()
    out = b"".join(map(name_field, names)) + struct.pack("<IIIQH", 8000, 0, 1, flags, len(path)) + path
    out += b"".join(bytes([len(r)]) + r for r in responses)
    return head(SINGLE, len(out), when, seed) + out


def read(data):
    """(decks, responses, seed, flags), only for replays written by build()."""
    magic, _, _, _, _, _, _, *seed = struct.unpack_from("<6I8xQ4Q", data)
    if magic != MAGIC:
        raise ValueError("not a replay from ygo-lab")
    pos = struct.calcsize("<6I8xQ4Q") + 2 * 44 + 12
    (flags,) = struct.unpack_from("<Q", data, pos)
    pos += 8

    def u32():
        nonlocal pos
        pos += 4
        return struct.unpack_from("<I", data, pos - 4)[0]

    decks = [tuple([u32() for _ in range(u32())] for _ in range(2)) for _ in range(2)]
    u32()
    responses = []
    while pos < len(data):
        n = data[pos]
        responses.append(data[pos + 1 : pos + 1 + n])
        pos += 1 + n
    return decks, responses, tuple(seed), flags


def rerun(data):
    """Plays the file on a fresh duel, like EDOPro does, and returns every zone of both players."""
    decks, responses, seed, flags = read(data)
    left = iter(responses)
    with E.Duel(decks, seed, flags=flags) as duel:
        while True:
            status = duel.process()
            for msg, _ in duel.messages():
                if msg == 1:
                    raise RuntimeError("the engine rejected a recorded choice")
            if status == E.END:
                break
            if status == E.AWAITING:
                r = next(left, None)
                if r is None:
                    break
                duel.respond(r)
        if duel.errors:
            raise RuntimeError(duel.errors[0])
        return board(duel)


def board(duel):
    return [[duel.query(p, loc) for loc in (E.MZONE, E.SZONE, E.HAND, E.GRAVE, E.REMOVED)] for p in (0, 1)]
