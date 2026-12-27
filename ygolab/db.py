"""DuelingBook replays: save the data a player copied, print it as a timeline, draft an engine line.

DuelingBook is manual: the log says which cards were moved, not which effects resolved. The board here is rebuilt from
those moves and compared with the hand sizes that DuelingBook writes into its log.
"""
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from . import ignis
from .deck import code
from .line import FILLER
from .paths import DATA

REPLAYS = DATA / "replays"
DOWNLOADS = Path.home() / "Downloads"
NOISE = re.compile(r"Viewed|Stopped viewing|Shuffled|Signaled|Thinking|Finished siding|Left duel|Won Rock|Offered|Accepted")
PHASES = {"Entered Main Phase 1": None, "Entered Standby Phase": None, "Entered End Phase": None, "Entered Draw Phase": None,
          "Entered Battle Phase": "battle", "Entered Main Phase 2": "main2", "Ended turn": "end"}
MOVE = re.compile(r"(?P<verb>Added|Returned|Sent|Banished|Placed|Set|Activated(?: Field Spell)?|(?:\w+ )?Summoned)"
                  r"(?P<banished> banished)?(?P<down> Set)? X(?: \(\d+/\d+\))?(?: from (?P<src>.+?))?"
                  r"(?P<onto> onto X)?(?: (?:to|in) (?P<dst>.+?))?(?: \((?:ATK|DEF)\))?")
PAUSE = 20  # seconds


def clipboard():
    for tool in (["pbpaste"], ["wl-paste"], ["xclip", "-o", "-selection", "clipboard"]):
        if shutil.which(tool[0]):
            return subprocess.run(tool, capture_output=True, text=True).stdout
    return ""


def is_replay(text):
    try:
        return "plays" in json.loads(text)
    except (ValueError, TypeError):
        return False


def save(file=None):
    """From a file, otherwise a new download of the bookmark in docs/replays.md, otherwise the clipboard."""
    if not file:
        newest = max(DOWNLOADS.glob("duelingbook-*.json"), key=lambda f: f.stat().st_mtime, default=None)
        last = max((f.stat().st_mtime for f in REPLAYS.glob("*.json")), default=0)
        if newest and newest.stat().st_mtime > last:  # older ones are saved already
            file = newest
    text = Path(file).expanduser().read_text() if file else clipboard()
    if not is_replay(text):
        raise SystemExit("this is not the data of a replay. See docs/replays.md")
    path = REPLAYS / f"{json.loads(text)['id']}.json"
    REPLAYS.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def load(replay):
    path = Path(replay)
    if not path.suffix:
        path = REPLAYS / f"{str(replay).split('-')[-1]}.json"
    if not path.exists():
        raise SystemExit(f"{path} is missing, save it first: ./lab db save")
    return Replay(json.loads(path.read_text()))


def place(text):
    """(place, hand size or None). Zones stay as DuelingBook names them, both Extra Monster Zones become EMZ-L and EMZ-R."""
    if m := re.fullmatch(r"hand(?: \(\d+/(\d+)\))?", text):
        return "hand", m[1] and int(m[1])
    if m := re.fullmatch(r"(Left|Right) (?:EMZ|Extra Monster Zone)", text):
        return "EMZ-" + m[1][0], None
    if re.fullmatch(r"(top|bottom) of deck", text, re.I):
        return "Deck", None
    return text, None


class Replay:
    def __init__(self, data):
        self.data = data
        self.players = [data["player1"]["username"], data["player2"]["username"]]
        self.cards = {}
        for p in data["plays"]:
            for c in [p.get("card"), *(p.get("cards") or [])]:
                if isinstance(c, dict) and c.get("name"):
                    self.cards.setdefault(c["name"], c)
        names = sorted(self.cards, key=len, reverse=True)  # names can contain quotes, so the longest one has to win
        self.names = re.compile('"(' + "|".join(map(re.escape, names)) + ')"')
        self.games = self._games()

    def _games(self):
        games = []
        for p in self.data["plays"]:
            if p["play"] == "Pick first":
                games.append([])
            if games:
                games[-1].append(p)
        return [Game(self, plays) for plays in games]

    def opponent(self, name):
        return self.players[self.players[0] == name]


class Game:
    def __init__(self, replay, plays):
        self.replay, self.plays = replay, plays
        self.first = plays[0]["username"] if plays[0].get("username") else self.entries(plays[0])[0]["username"]
        self.loser = next((p["username"] for p in plays if p["play"] == "Admit defeat"), None)

    @staticmethod
    def entries(play):
        log = play.get("log") or []
        return [e for e in (log if isinstance(log, list) else [log]) if e]

    def run(self, viewer=None, until=None):
        """Yield (event, second, player, text, template, card names) and keep the board up to date.

        With a viewer, everything that player could not see is hidden."""
        self.board = {p: dict(hand=[], zones={}, mats={}, gy=[], banished=[], lp=8000) for p in self.replay.players}
        self.problems, self.over = [], False
        last = self.plays[0]["seconds"]
        turn, active = 1, self.first
        for play in self.plays:
            now = play["seconds"]
            if until is not None and now > until:
                break
            if now - last >= PAUSE:
                yield "pause", now, None, f"({now - last} s)", "", []
            last = now
            if play["play"] == "Start turn":
                turn, active = turn + 1, play["username"]
                yield "turn", now, active, f"Turn {turn}", "", []
            for e in self.entries(play):
                who, private = e["username"], e.get("private_log") or e["public_log"]
                public = e["public_log"]
                if e["type"] == "chat":
                    yield "chat", now, who, public, "", []
                    continue
                found = self.replay.names.findall(private)
                template = self.replay.names.sub("X", private)
                if NOISE.match(template):
                    continue
                if not self.over:
                    self.apply(now, who, template, found, public)
                self.over |= play["play"] == "Admit defeat"
                yield "move", now, who, private if viewer in (None, who) else public, template, found
            if play["play"] == "Pick first":
                yield "turn", now, active, "Turn 1", "", []

    # board

    def apply(self, now, who, t, names, public):
        b = self.board[who]
        known = bool(names) and f'"{names[0]}"' in public

        def problem(text):
            self.problems.append(f"{now}: {text} [{t.replace('X', names[0] if names else 'X', 1)}]")

        def take(where, name):
            pile = {"hand": b["hand"], "GY": b["gy"], "banished": b["banished"]}.get(where)
            if pile is not None:
                hit = next((c for c in pile if c[0] == name), None)
                if hit:
                    pile.remove(hit)
                else:
                    problem(f"not in {where}")
            elif where in b["zones"]:
                if b["zones"][where][0] != name:
                    problem(f"{where} has {b['zones'][where][0]}")
                del b["zones"][where]
                for m in b["mats"].pop(where, []):  # materials go where rules say, almost always the GY
                    b["gy"].append((m, True))
            elif where not in ("Deck", "Extra Deck"):
                problem(f"nothing in {where}")

        if m := re.fullmatch(r"(Lost|Gained) (\d+) LP", t):
            b["lp"] += int(m[2]) * (1 if m[1] == "Gained" else -1)
        elif t == "Drew X":
            b["hand"].append((names[0], False))
        elif m := re.fullmatch(r"Overlayed X in (.+) onto X in (.+)", t):
            src, dst = place(m[1])[0], place(m[2])[0]
            b["zones"].pop(src, None)
            b["mats"].setdefault(dst, []).append(names[0])
        elif m := re.fullmatch(r"Detached Xyz Material X from X in (.+)", t):
            mats = b["mats"].get(place(m[1])[0], [])
            if names[0] in mats:
                mats.remove(names[0])
            else:
                problem("not a material")
            b["gy"].append((names[0], True))
        elif m := MOVE.fullmatch(t):
            name = names[0]
            src, size = place(m["src"]) if m["src"] else ("banished" if m["banished"] else None, None)
            dst = place(m["dst"])[0] if m["dst"] else None
            if m["verb"] == "Banished":
                dst = "banished"
            elif m["verb"] == "Activated Field Spell":
                dst = "Field"
            if size is not None and size != len(b["hand"]):
                problem(f"DuelingBook counts {size} cards in hand, the board has {len(b['hand'])}")
            down = m["verb"] == "Set"
            if src is None:  # the card stays where it is and is flipped
                old = b["zones"].get(dst)
                if not old or old[0] != name:
                    problem(f"not in {dst}")
                b["zones"][dst] = (name, down, bool(old and old[2]) or known)
                return
            if m["onto"]:
                b["mats"].setdefault(dst, []).append(b["zones"].pop(dst, (names[1],))[0])
            take(src, name)
            if dst == "hand":
                b["hand"].append((name, known))
            elif dst in ("GY", "banished"):
                b["gy" if dst == "GY" else dst].append((name, True))
            elif dst not in ("Deck", "Extra Deck"):
                if dst in b["zones"]:
                    problem(f"{dst} already has {b['zones'][dst][0]}")
                b["zones"][dst] = (name, down, known or not down)
        elif not (t in PHASES or re.match(r"Declared|Pointed|Attacked|Chose|Admitted|Changed", t)):
            problem("this log line is not understood")

    def show(self, viewer=None):
        out = []
        for p in sorted(self.board, key=lambda p: p != (viewer or self.first)):
            b, hidden = self.board[p], viewer not in (None, p)
            hand = Counter(n if k or not hidden else "?" for n, k in b["hand"])
            down = lambda z: ("Set card" if hidden and not z[2] else f"{z[0]} (Set)") if z[1] else z[0]
            zones = [f"{k} {down(z)}" + (f" [{', '.join(b['mats'][k])}]" if b["mats"].get(k) else "") for k, z in sorted(b["zones"].items())]
            out.append(f"  {p}: {b['lp']} LP | hand {len(b['hand'])}: {', '.join(f'{n}x {c}' if n > 1 else c for c, n in hand.items()) or '-'}")
            out += [f"    {label}: {'; '.join(v)}" for label, v in (
                ("field", zones), ("GY", [n for n, _ in b["gy"]]), ("banished", [n for n, _ in b["banished"]])) if v]
        return "\n".join(out)


def timeline(replay, number, viewer=None, until=None):
    game = replay.games[number - 1]
    out = [f"Game {number}: {game.first} goes first" + ("" if until or not game.loser else f", {replay.opponent(game.loser)} wins")]
    for kind, now, who, text, *_ in game.run(viewer, until):
        if kind == "turn":
            out += ["", f"== {text}, {who}", game.show(viewer)]
        elif kind == "pause":
            out.append(f"      {text}")
        else:
            out.append(f"{now:>5} {who}{' says' if kind == 'chat' else ''}: {text}")
    if not game.over:
        out += ["", "== Board now", game.show(viewer)]
    return "\n".join(out), game.problems


def summary(replay):
    out = [f"{' vs '.join(replay.players)}, {len(replay.games)} games"]
    for n, g in enumerate(replay.games, 1):
        for _ in g.run():
            pass
        winner = replay.opponent(g.loser) + " wins" if g.loser else "no result in the log"
        out.append(f"  game {n}: {g.first} first, {winner}, {len(g.problems)} places where the board does not fit the log")
    return "\n".join(out)


# engine line

def engine_name(card):
    """The engine can know a card under an older name, so the passcode decides."""
    serial = card.get("serial_number")
    known = ignis.find(card["name"], int(serial) if str(serial or "").isdigit() else None)
    return ignis.name(known or code(card["name"]))


def draft(replay, number, folder):
    """A .line file with the real hands and draws and a first guess for every step. It has to be corrected by hand."""
    game, missing = replay.games[number - 1], []
    me, opp = game.first, replay.opponent(game.first)
    names = {}
    for n, c in replay.cards.items():
        try:
            names[n] = engine_name(c)
        except ValueError:
            missing.append(n)
            names[n] = n
    drawn, seen, steps = {me: [], opp: []}, {me: {}, opp: {}}, []
    for g in replay.games:  # cards of the other games help to fill the decks
        for kind, _, who, _, t, found in g.run():
            if kind == "move" and not g.over and not t.startswith("Pointed"):
                for n in found[:1]:
                    seen[who][names[n]] = None
    at = lambda z: {"h": "@hand", "G": "@gy", "M": "@field", "E": "@field", "S": "@set"}.get(z[0], "")
    active = me
    for kind, now, who, text, t, found in game.run():
        if game.over:
            break
        if kind == "turn":
            active = who
            steps.append(f"# == {text}")
        if kind != "move" or t.startswith("Chose"):
            continue
        side = "" if who == me else "opp: "
        card = names[found[0]] if found else ""
        step, sure = None, True
        if t == "Drew X":
            drawn[who].append(card)
            continue
        if t in PHASES:
            step = PHASES[t]
            if not step:
                continue
        elif t.startswith("Pointed"):
            step = f"pick {card}"
        elif m := re.match(r"Declared effect of X (?:in|from) (.+)", t):
            step = f"activate {card} {at(place(m[1])[0])}".strip()
        elif t.startswith("Attacked"):
            step = f"attack {card}"
        elif (m := MOVE.fullmatch(t)) and card:
            verb, src, dst = m["verb"], m["src"] and place(m["src"])[0], m["dst"] and place(m["dst"])[0]
            if verb == "Normal Summoned":
                step = f"summon {card}"
            elif verb.startswith("Activated"):
                step = f"activate {card} {'@hand' if src == 'hand' else '@set'}"
            elif verb == "Set" and src == "hand":
                step = f"{'setmonster' if dst[0] in 'ME' else 'set'} {card}"
            elif src == "hand" and (verb == "Banished" or who != active):
                step = f"activate {card} @hand"  # hand traps, and cards that banish themselves as cost
            elif src == "Extra Deck":
                step = f"special {card}"
            elif src == "Deck":
                step = f"pick {card}"
            else:
                step, sure = f"pick {card}", False  # cost, material, hand trap or the result of an effect
            if dst and re.fullmatch(r"M-\d", dst) and "Summoned" in verb:
                step += f"\n{'' if sure else '# ? '}{side}zone {dst[-1]}"
        head, *more = (step or "?").split("\n")
        steps += [f"{'' if sure and step else '# ? '}{side}{head}   # {now}: {text}", *more]
    folder.mkdir(parents=True, exist_ok=True)
    extra = {n for n in names.values() if (c := ignis.cards().get(ignis.find(n))) and c["type"] & ignis.TYPE_EXTRA}
    main = [f"3 {n}" for n in seen[me] if n not in extra]
    (folder / f"game{number}.deck.txt").write_text("\n".join(["[main]", *main, f"{max(40 - 3 * len(main), 1)} {FILLER}", "", "[extra]",
                                                 *(f"1 {n}" for n in seen[me] if n in extra)]) + "\n")
    join = lambda cards: "; ".join(cards)
    path = folder / f"game{number}.line"
    path.write_text("\n".join([
        f"title: DuelingBook {replay.data['id']} game {number}", f"deck: game{number}.deck.txt",
        f"hand: {join(drawn[me][:5])}", f"draw: {join(drawn[me][5:])}",
        f"opp_hand: {join(drawn[opp][:5])}", f"opp_draw: {join(drawn[opp][5:])}",
        f"opp_deck: {join(n for n in seen[opp] if n not in extra for _ in range(3))}",
        f"opp_extra: {join(n for n in seen[opp] if n in extra)}", "", "steps:", *steps]) + "\n")
    return path, missing
