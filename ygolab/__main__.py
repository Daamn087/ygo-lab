import argparse
import sys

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
    issues = legality.check(d)
    print("\n".join(issues) or "Legal in the TCG today")


def cmd_import(a):
    from . import legality

    print(legality.from_duelingbook(a.id), end="")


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
        except LineError as e:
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
            with open(a.replay, "wb") as f:
                f.write(build(run.decks, run.responses))
            print(f"replay: {a.replay}")
    sys.exit(bool(failed))


def cmd_interrupt(a):
    from .line import Line, interruptions

    line = Line(a.line)
    for hit, stopped, board, summons in interruptions(line, a.card):
        print(f"\nafter: {hit}\n  " + (f"line stops at: {stopped}" if stopped else "line still works"))
        for zone in ("field", "set", "hand"):
            names = [n for n, _ in board[zone]] if zone == "field" else board[zone]
            print(f"  {zone}: {'; '.join(names) or '-'}")


def main():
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
    q.add_argument("--upcoming", action="store_true", help="also cards without a TCG release")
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
    add("import", cmd_import, "print a DuelingBook deck as deck.txt").add_argument("id")

    q = add("odds", cmd_odds, "exact opening odds")
    q.add_argument("file")
    q.add_argument("condition", nargs="*", help="for example 'starter>=1 and non_engine>=1', without one: every group")
    q.add_argument("--hand", type=int, default=5)

    q = add("play", cmd_play, "play combo lines on the EDOPro engine")
    q.add_argument("lines", nargs="+")
    q.add_argument("-v", "--verbose", action="store_true", help="also show effects the line does not use")
    q.add_argument("-q", "--quiet", action="store_true", help="only the result")
    q.add_argument("--replay", help="write an EDOPro replay to this file")

    q = add("interrupt", cmd_interrupt, "a line against one hand trap, at every point where it can be used")
    q.add_argument("line")
    q.add_argument("card")

    a = p.parse_args()
    a.fn(a)


main()
