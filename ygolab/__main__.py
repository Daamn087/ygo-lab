import argparse
import sys
from pathlib import Path

from . import carddb


def cmd_setup(a):
    from . import update

    update.setup()


def cmd_update(a):
    from . import update

    update.update()


def cmd_set(a):
    from . import update

    print(update.set_report(a.name))


def cmd_card(a):
    from . import rulings

    hits = carddb.search_name(" ".join(a.name))
    if not hits:
        sys.exit("no card has all these words in its name")
    if len(hits) > 1:
        for c in hits[:40]:
            print(carddb.one_line(c))
        return
    print(carddb.full(hits[0]))
    for note in rulings.local(hits[0]["name"]):
        print(f"\nOur notes: {note}")


def cmd_find(a):
    hits = carddb.find(a.text or (), a.without or (), a.name, a.kind, a.attribute, a.race, a.archetype, a.level, a.link,
                       a.atk, a.defense, a.all, a.upcoming)
    for c in hits[: a.limit]:
        print(carddb.one_line(c) if a.short else carddb.full(c) + "\n")
    more = f", {a.limit} shown (--limit)" if len(hits) > a.limit else ""
    print(f"{len(hits)} cards{more}")


def cmd_ruling(a):
    from . import rulings

    print(rulings.report(a.name, a.with_card, a.text))


def cmd_deck(a):
    from . import deck, legality

    d = deck.Deck(a.file)
    if a.ydk:
        print(deck.ydk(d), end="")
        return
    print(f"Main {d.main.total()}, Extra {d.extra.total()}, Side {d.side.total()}")
    problems, waiting = legality.check(d)
    print("\n".join(problems + waiting) or "Legal in the TCG today")
    if waiting and not problems:
        print("Legal once the announced cards are out")


def cmd_import(a):
    from . import legality

    text = legality.from_duelingbook(a.id)
    if not a.into:
        print(text, end="")
        return
    legality.replace_list(Path(a.into), text)
    cmd_deck(argparse.Namespace(file=a.into, ydk=False))


def cmd_odds(a):
    from . import odds

    print(odds.report(a.file, a.condition, a.hand))


def cmd_play(a):
    from .line import Line, LineError, Run, show
    from .replay import build

    failed = 0
    for path in a.lines:
        try:
            line = Line(path)
            run = Run(line, verbose=a.verbose).play()
        except (LineError, ValueError) as e:
            print(f"STOPPED {e}")
            failed += 1
            continue
        if not a.verbose and not a.quiet:
            print("\n".join(run.log))
        print(f"OK {path}: {line.meta['title']}")
        for w in run.warnings:
            print(f"  warning: {w}")
        if not a.quiet:
            print(show(run.final[0]))
            if run.turn > 1:
                print("Opponent\n" + show(run.final[1]))
        if a.replay:
            out = Path(a.replay)
            if out.is_dir():
                out /= f"ygo-lab {line.path.parent.parent.name} {line.path.stem}.yrp"
            out.write_bytes(build(run.decks, run.responses))
            print(f"replay: {out}")
    sys.exit(bool(failed))


def cmd_interrupt(a):
    from .line import Line, interruptions

    groups = {}
    for hit, stopped, board, _ in interruptions(Line(a.line), a.card):
        zones = [("field", [n for n, _ in board["field"]]), ("set", board["set"]), ("hand", board["hand"])]
        result = "\n".join(f"  {z}: {'; '.join(sorted(names)) or '-'}" for z, names in zones)
        groups.setdefault((stopped, result), []).append(hit)
    for (stopped, result), hits in groups.items():
        print("\nused after:")
        print("\n".join(f"  * {h.splitlines()[0][:110]}" for h in hits))
        print((f"the line stops at: {stopped}" if stopped else "the line still works") + "\n" + result)
    if not groups:
        print("The card can never be used against this line.")


def cmd_duel(a):
    from . import live

    if a.action == "join":
        print(live.join(a.host, a.port, a.password, a.deck, a.name, a.second, a.timeout))
    elif a.action == "do":
        print(live.request(do="steps", steps=a.steps, why=a.why, timeout=a.timeout))
    elif a.action == "watch":
        print(live.watch(a.timeout))
    elif a.action == "say":
        print(live.request(do="say", text=a.text, timeout=0))
    else:
        print(live.request(do=a.action, timeout=a.timeout))


def main():
    if sys.platform == "win32":
        sys.exit("On Windows, run this inside WSL. EDOPro's Windows engine is 32-bit and does not load in normal Python.")
    p = argparse.ArgumentParser(prog="lab", description="Yu-Gi-Oh! deck research tools (TCG)")
    sub = p.add_subparsers(required=True, metavar="command")

    def add(name, fn, text):
        q = sub.add_parser(name, help=text, description=text)
        q.set_defaults(fn=fn)
        return q

    add("setup", cmd_setup, "download card data, engine and scripts")
    add("update", cmd_update, "refresh everything and report what changed for our decks")
    add("set", cmd_set, "cards of a set and what they mean for our decks").add_argument("name")
    add("card", cmd_card, "exact card text, legality and our notes").add_argument("name", nargs="+")

    q = add("find", cmd_find, "search cards by text and stats, TCG-legal only by default")
    q.add_argument("text", nargs="*", help="regular expressions that all have to be in the card text")
    q.add_argument("--without", action="append", help="must not be in the text")
    q.add_argument("--name")
    q.add_argument("--kind", help="words of the card type, for example 'link', 'xyz', 'quick-play', 'tuner'")
    q.add_argument("--attribute")
    q.add_argument("--race")
    q.add_argument("--archetype")
    for opt in ("level", "link", "atk"):
        q.add_argument("--" + opt, help="4, <=4, >=4 or 3-5" + (", also for ranks" if opt == "level" else ""))
    q.add_argument("--def", dest="defense")
    q.add_argument("--upcoming", action="store_true", help="also cards of announced TCG sets")
    q.add_argument("--all", action="store_true", help="also forbidden and OCG-only cards")
    q.add_argument("--short", action="store_true")
    q.add_argument("--limit", type=int, default=25)

    q = add("ruling", cmd_ruling, "OCG rulings and our own notes, with a confidence label")
    q.add_argument("name")
    q.add_argument("--with", dest="with_card", help="only Q&As that also involve this card")
    q.add_argument("--text", help="only Q&As with this text")

    q = add("deck", cmd_deck, "check a deck.txt for size and legality")
    q.add_argument("file")
    q.add_argument("--ydk", action="store_true", help="print it as an EDOPro deck")
    q = add("import", cmd_import, "read a public DuelingBook deck")
    q.add_argument("id")
    q.add_argument("--into", help="replace the list in this deck.txt, keep its groups")

    q = add("odds", cmd_odds, "exact opening odds")
    q.add_argument("file")
    q.add_argument("condition", nargs="*", help="for example 'starter>=1 and non_engine>=1', without one: every group")
    q.add_argument("--hand", type=int, default=5)

    q = add("play", cmd_play, "play combo lines on the EDOPro engine")
    q.add_argument("lines", nargs="+")
    q.add_argument("-v", "--verbose", action="store_true", help="also show effects the line does not use")
    q.add_argument("-q", "--quiet", action="store_true", help="only the result")
    q.add_argument("--replay", help="write an EDOPro replay to this file, or one per line into this folder")

    q = add("interrupt", cmd_interrupt, "a line against one hand trap, at every point where it can be used")
    q.add_argument("line")
    q.add_argument("card")

    q = add("duel", cmd_duel, "play a live duel in an EDOPro room, see docs/duel.md")
    actions = q.add_subparsers(dest="action", required=True, metavar="action")

    def action(name, text):
        q = actions.add_parser(name, help=text, description=text)
        q.add_argument("--timeout", type=float, default=280, help="seconds until the command returns, the duel goes on")
        return q

    q = action("join", "take a seat in a room, also before it is open")
    q.add_argument("deck")
    q.add_argument("--host", default="127.0.0.1")
    q.add_argument("--port", type=int, default=7911)
    q.add_argument("--password", default="")
    q.add_argument("--name", default="Fred")
    q.add_argument("--second", action="store_true", help="go second after winning rock paper scissors")
    q = action("do", "answer with one or more steps, like in a combo line")
    q.add_argument("steps", nargs="+")
    q.add_argument("--why", help="the reason, for the duel log")
    action("wait", "wait until there is something to decide")
    action("watch", "pass until the opponent does something that matters")
    action("show", "board and open decision")
    action("say", "write in the chat of the room").add_argument("text")
    action("quit", "surrender and leave")

    a = p.parse_args()
    a.fn(a)


main()
