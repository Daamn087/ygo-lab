"""One spot of a line as a replay with notes, and as a puzzle to play it differently.

EDOPro replays have no room for text. But a replay of a puzzle runs the puzzle's script again, and what a script prints
appears in the chat. So the board and the notes go into a script, and the replay only holds the choices after that.
Only the board is taken over. Effects that are already used or still applied that turn are not, so start at the end of a turn
or before the first play of one.
"""
import re
import textwrap

from . import engine as E
from . import ignis, replay
from .line import LineError, Run
from .value import DRAFT

ATTACK_FIRST_TURN = 0x2
SUMMONED = {0x40: "FUSION", 0x80: "RITUAL", 0x2000: "SYNCHRO", 0x800000: "XYZ", ignis.TYPE_LINK: "LINK"}
WIDTH = 85  # characters in one line of the chat

NOTES = """
local notes={%s}
local line={%s} -- activated cards; when somebody plays something else, the notes stop
local count=0
local function say(after)
	for _,n in ipairs(notes) do
		if not n.done and (after and n.after and n.count<=count or not after and not n.after and n.count==count) then
			n.done=true
			for _,line in ipairs(n) do Debug.Message(line) end
			Debug.ShowHint(table.concat(n,"\\n"))
		end
	end
end
local function on(event,f)
	local e=Effect.GlobalEffect()
	e:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
	e:SetCode(event)
	e:SetOperation(f)
	Duel.RegisterEffect(e,0)
end
on(EVENT_CHAINING,function(e,tp,eg,ep,ev,re)
	count=count+1
	if re:GetHandler():GetOriginalCode()~=line[count] then notes={} end
	say(false)
end)
on(EVENT_CHAIN_END,function() say(true) end)
say(false)
"""


def quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def script(title, scene, notes, activated):
    _, turn, lp, zones = scene
    flags = E.FLAGS | (ATTACK_FIRST_TURN if turn > 1 else 0)
    out = [f"--[[message\n{title}\nYou play both sides. The replay with the same name shows the line.\n]]", f"Debug.ReloadFieldBegin({flags:#x},0)"]
    for p in (0, 1):
        out.append(f"Debug.SetPlayerInfo({p},{lp[p]},0,1)")
        for loc, cards in zones[p].items():
            for seq, card in enumerate(cards):
                if not card:
                    continue
                code, position, materials = card
                onfield = loc in (E.MZONE, E.SZONE)
                place = f"{p},{p},{loc},{seq if onfield else 0}"
                kind = ignis.cards()[code]["type"]
                how = next((n for t, n in SUMMONED.items() if kind & t), None) if loc == E.MZONE else None
                line = f"Debug.AddCard({code},{place},{position},true) -- {ignis.name(code)}"
                out.append(f"Debug.PreSummon({line.split(' -- ')[0]},SUMMON_TYPE_{how}) -- {ignis.name(code)}" if how else line)
                out += [f"Debug.AddCard({m},{place},{position},true) -- material" for m in materials]
    out.append("Debug.ReloadFieldEnd()")
    lua = ",".join("{count=%d,after=%s,%s}" % (n, "false" if is_open or not n else "true", ",".join(map(quote, textwrap.wrap(text, WIDTH))))
                   for n, is_open, text in notes)
    return "\n".join(out) + NOTES % (lua, ",".join(map(str, activated))), flags


class SceneRun(Run):
    """The steps after 'scene', on the board that the script builds."""

    def __init__(self, line, scene, lua):
        super().__init__(line)
        self.i, self.lua = scene[0], lua

    def open(self):
        return E.Duel([([], []), ([], [])], hand=0, script=self.lua)


def visible(run):
    return [[z for i, z in enumerate(p) if i != 2] + [sorted(c[0] for c in p[2])] for p in run.board], run.lp


def write(line, name, edopro, names):
    if not (edopro / "replay").is_dir():
        raise LineError(f"{edopro} is not a folder of EDOPro")
    full = Run(line).play()
    if not full.scene:
        raise LineError("the line needs a 'scene' step where the scene starts")
    name = re.sub(r"[^\w ,.()-]", "", name or line.meta["title"]).strip()
    first = SceneRun(line, full.scene, script(name, full.scene, [], [])[0]).play()  # when do the notes come?
    notes = first.notes
    if any(re.search(r"\bscores?\b", text, re.I) for *_, text in notes):
        notes = [(0, False, DRAFT)] + notes
    lua, flags = script(name, full.scene, notes, first.activations)
    run = SceneRun(line, full.scene, lua).play()
    if visible(run) != visible(full):
        raise LineError("the scene does not end on the board of the line. Start it at the end of a turn")
    said = sum((textwrap.wrap(text, WIDTH) for *_, text in notes), [])
    if run.duel.printed != said:
        raise LineError(f"not every note appears: {run.duel.printed}")
    path = f"puzzles/ygo-lab/{name}.lua"
    (edopro / path).parent.mkdir(parents=True, exist_ok=True)
    (edopro / path).write_text(lua)
    out = edopro / "replay" / f"{name}.yrp"
    out.write_bytes(replay.build_scene("./" + path, flags, run.responses, names))
    return out, edopro / path
