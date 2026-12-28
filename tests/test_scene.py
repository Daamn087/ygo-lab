import struct
import tempfile
import unittest
from pathlib import Path

from ygolab.paths import CARDS, DECKS

HEAD = f"""title: Ash: test
deck: {DECKS / 'amazoness-magnet' / 'deck.txt'}
hand: Forbidden Spell; Infinite Imperm; Ash Blossom; Fuwalos; Droll
opp_hand: Reinforcement of the Army; Pot of Greed
opp_deck: Marauding Captain; Marauding Captain; Goblindbergh; Goblindbergh; Goblindbergh
steps:
summon Forbidden Spell
"""
START = "scene\nnote Start.\nend\n"
ASH = "opp: activate Reinforcement of the Army\nnote \"Ash\" now!\nactivate Ash Blossom\nnote It is negated.\nopp: end\n"


@unittest.skipUnless(CARDS.exists(), "run ./lab setup first")
class Scene(unittest.TestCase):
    def line(self, steps):
        from ygolab.line import Line

        f = Path(tempfile.mkdtemp()) / "t.line"
        f.write_text(HEAD + steps)
        return Line(f)

    def write(self, steps):
        from ygolab.scene import write

        edopro = Path(tempfile.mkdtemp())
        (edopro / "replay").mkdir()
        return edopro, *write(self.line(steps), None, edopro, ("Me", "You"))

    def test_replay_points_to_the_script_and_holds_the_choices(self):
        edopro, replay, lua = self.write(START + ASH)  # write() itself compares the boards and the notes
        data = replay.read_bytes()
        self.assertTrue(struct.unpack_from("<I", data, 8)[0] & 0x8)
        pos = struct.calcsize("<6I8xQ4Q") + 80 + 12 + 8
        size = struct.unpack_from("<H", data, pos)[0]
        path = data[pos + 2 : pos + 2 + size].decode()
        self.assertEqual((edopro / path).resolve(), lua.resolve())
        pos += 2 + size
        while pos < len(data):
            pos += 1 + data[pos]
        self.assertEqual(pos, len(data))

    def test_notes_stop_when_another_line_is_played(self):
        from ygolab.line import Run
        from ygolab.scene import SceneRun

        _, _, lua = self.write(START + ASH)
        other = self.line(START + "opp: activate Pot of Greed\nopp: activate Reinforcement of the Army\nactivate Ash Blossom\nopp: end\n")
        run = SceneRun(other, Run(other).play().scene, lua.read_text()).play()
        self.assertEqual(run.duel.printed, ["Start."])

    def test_a_score_in_the_notes_is_marked_as_a_draft(self):
        from ygolab.value import DRAFT

        shown = lambda steps: DRAFT[:40] in self.write(steps)[2].read_text()
        self.assertTrue(shown(START + ASH.replace("It is negated.", "Score +72 against +52.")))
        self.assertFalse(shown(START + ASH))

    def test_a_line_without_a_scene_is_refused(self):
        from ygolab.line import LineError

        with self.assertRaises(LineError):
            self.write("end\n")


if __name__ == "__main__":
    unittest.main()
