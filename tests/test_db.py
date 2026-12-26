import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ygolab import db
from ygolab.paths import CARDS

SPELL = 'Ars Magna "Citrinitas"'  # quotes in the name
ROTA, ASH, FIGHTER = "Reinforcement of the Army", "Ash Blossom & Joyous Spring", "Amazoness Fighter - Instant Kill Dance"
CODES = {SPELL: 37279096, ROTA: 32807846, ASH: 14558127, FIGHTER: 44618916}


def play(name, second, who, private, public=None, kind="duel"):
    return dict(play=name, seconds=second, username=who, log=dict(private_log=private, public_log=public or private, type=kind, username=who))


def replay(*plays):
    draws = [dict(private_log=f'Drew "{c}"', public_log="Drew a card", type="duel", username=who)
             for who, c in (("Me", ROTA), ("Opp", ASH), ("Opp", SPELL))]
    first = dict(play="Pick first", seconds=1, username="Me", cards=[dict(name=n, serial_number=str(c)) for n, c in CODES.items()],
                 log=[dict(public_log="Chose to go first", type="game", username="Me"), *draws])
    return dict(id=7, date="", player1=dict(username="Me"), player2=dict(username="Opp"), plays=[first, *plays])


GAME = replay(
    play("Activate ST", 5, "Me", f'Activated "{ROTA}" from hand (1/1) to S-1'),
    play("To hand", 9, "Me", f'Added "{FIGHTER}" from Deck to hand'),
    play("To GY", 10, "Me", f'Sent "{ROTA}" from S-1 to GY'),
    play("Normal Summon", 12, "Me", f'Normal Summoned "{FIGHTER}" from hand (1/1) to M-1'),
    play("Declare", 13, "Me", f'Declared effect of "{FIGHTER}" in M-1'),
    play("End turn", 20, "Me", "Ended turn"),
    play("Start turn", 21, "Opp", "Entered Draw Phase"),
    play("Set ST", 25, "Opp", f'Set "{SPELL}" from hand (2/2) to S-2', "Set card from hand (2/2) to S-2"),
    play("Admit defeat", 30, "Me", "Admitted defeat", kind="game"),
)


class Timeline(unittest.TestCase):
    def show(self, data=GAME, **k):
        return db.timeline(db.Replay(data), 1, **k)

    def test_the_opponents_hidden_cards_stay_hidden(self):
        text, problems = self.show(viewer="Me")
        self.assertNotIn(SPELL, text)
        self.assertNotIn(ASH, text)
        self.assertIn("Set card from hand", text)
        self.assertEqual(problems, [])
        self.assertIn(SPELL, self.show()[0])

    def test_a_searched_card_stays_known(self):
        data = replay(play("To hand", 9, "Opp", f'Added "{FIGHTER}" from Deck to hand'))
        self.assertIn(f"hand 3: 2x ?, {FIGHTER}", self.show(data, viewer="Me")[0])

    def test_until_shows_the_board_of_that_moment(self):
        text, _ = self.show(viewer="Me", until=10)
        self.assertTrue(text.endswith("Opp: 8000 LP | hand 2: 2x ?"), text)
        self.assertIn(f"hand 1: {FIGHTER}", text)
        self.assertNotIn("wins", text)

    def test_a_missing_move_is_reported(self):
        lost = json.loads(json.dumps(GAME))
        del lost["plays"][2]  # the search
        self.assertTrue(any("not in hand" in p for p in self.show(lost)[1]))

    def test_an_unknown_log_line_is_reported(self):
        self.assertIn("not understood", self.show(replay(play("New", 5, "Me", f'Teleported "{ASH}" somewhere')))[1][0])


class Save(unittest.TestCase):
    def test_a_new_download_wins_over_an_old_clipboard_but_only_once(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "duelingbook-7.json").write_text(json.dumps(GAME))
        copied = json.dumps(GAME | {"id": 8})
        with mock.patch.multiple(db, clipboard=lambda: copied, DOWNLOADS=folder, REPLAYS=folder / "out"):
            self.assertEqual(db.save().name, "7.json")
            self.assertEqual(db.save().name, "8.json")

    def test_anything_else_is_refused(self):
        f = Path(tempfile.mkdtemp()) / "x.json"
        for text in ("<html>", '{"action": "Error", "message": "Invalid Token"}', "5"):
            f.write_text(text)
            with self.assertRaises(SystemExit):
                db.save(f)


@unittest.skipUnless(CARDS.exists(), "run ./lab setup first")
class Draft(unittest.TestCase):
    def test_draft_has_engine_names_and_steps(self):
        path, missing = db.draft(db.Replay(GAME), 1, Path(tempfile.mkdtemp()))
        text = path.read_text()
        self.assertEqual(missing, [])
        self.assertIn('Ars Magna - "Citrinitas"', text)  # the engine's older name
        for step in (f"activate {ROTA} @hand", f"pick {FIGHTER}", f"summon {FIGHTER}\nzone 1".split("\n")[0], "end ", "opp: set Ars Magna"):
            self.assertRegex(text, r"(?m)^" + step)


if __name__ == "__main__":
    unittest.main()
