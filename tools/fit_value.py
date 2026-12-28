# /// script
# dependencies = ["pandas", "pyarrow", "scikit-learn"]
# ///
"""Fits the MEASURED weights of ygolab/value.py on YGO-Turns. Run: uv run tools/fit_value.py

Data: YGO-Turns 1.1 by da Silva Santos et al., CC BY 4.0, https://huggingface.co/datasets/Rifa456/YGO-Turns
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).parents[1]))
from ygolab import ignis
from ygolab.value import MEASURED, WEIGHTS, can_win, side

URL = "https://huggingface.co/datasets/Rifa456/YGO-Turns/resolve/v1.1/data/{}.parquet"
FACTORS = [*MEASURED, "threat"]
there = lambda v: isinstance(v, str) and v != "<PAD>"
code = lambda name: ignis.by_name().get(name.lower(), 0)
number = lambda v: 0 if pd.isna(v) else float(v)


def factors(row, p):
    monsters, field, tokens = [], [], 0
    for i in range(5):
        z = f"{p}_monster_zone_{i}_"
        if there(row[z + "name"]):
            down, attack = bool(row[z + "face_down"]), row[z + "position"] == "ATK"
            field.append((down, attack, number(row[z + "atk"]), number(row[z + "def"])))
            if row[z + "name"] == "Token":
                tokens += 1
            else:
                monsters.append((code(row[z + "name"]), down))
    spells = [(code(row[f"{p}_spell_zone_{i}_name"]), bool(row[f"{p}_spell_zone_{i}_face_down"]))
              for i in range(5) if there(row[f"{p}_spell_zone_{i}_name"])]
    if there(row[f"{p}_field_spell_zone_name"]):
        spells.append((code(row[f"{p}_field_spell_zone_name"]), False))
    pile = lambda name, n: [code(row[f"{p}_{name}_{i}"]) for i in range(n) if there(row[f"{p}_{name}_{i}"])]
    f = side(row[f"{p}_life_points"], monsters, spells, pile("hand", 10), pile("gy", 15))
    f["token"] += tokens
    return f, field


def load(split):
    x, y, match, old = [], [], [], []
    for row in pd.read_parquet(URL.format(split)).to_dict("records"):
        me, other = ("p2", "p1") if row["is_p1_turn"] else ("p1", "p2")  # me: the player whose turn is next
        (a, mine), (b, theirs) = factors(row, me), factors(row, other)
        walls = [(atk, True) if attack else (defense, False) for _, attack, atk, defense in theirs]
        a["threat"] = int(can_win([atk for down, _, atk, _ in mine if not down], walls, row[f"{other}_life_points"]))
        a["tempo"] = 1
        x.append([a[k] - b[k] for k in FACTORS])
        y.append(int((row["p1_won"] == 1) == (me == "p1")))
        match.append(row["match_id"])
        old.append(sum(s * (f["lp"] / 2 + f["monster"] + 0.3 * f["token"] + f["set"] + f["faceup"] + f["hand"]) for s, f in ((1, a), (-1, b))))
    return np.array(x, float), np.array(y), np.array(match), np.array(old)


fit = lambda x, y: LogisticRegression(fit_intercept=False, max_iter=2000).fit(x, y).coef_[0]
parts = [load("train"), load("validation")]
x, y, match = (np.concatenate([p[i] for p in parts]) for i in range(3))
test, won, _, old = load("test")
best = fit(x, y)
hand = best[FACTORS.index("hand")]
rng = np.random.default_rng(0)
rows = {m: np.where(match == m)[0] for m in np.unique(match)}
again = np.array([fit(x[i], y[i]) for i in (np.concatenate([rows[m] for m in rng.choice(list(rows), len(rows))]) for _ in range(60))])
print(f"one hand card = {hand:.3f} log-odds. Weights in hand cards, with the range of 90% of the resampled fits:")
for k, c, low, high in zip(FACTORS, best, *np.percentile(again, [5, 95], 0)):
    print(f"  {k:8} {c / hand:+5.2f}  [{low / hand:+5.2f}, {high / hand:+5.2f}]   used {WEIGHTS[k]:+.1f}   seen in {np.mean(x[:, FACTORS.index(k)] != 0):4.0%}")
used = np.array([WEIGHTS[k] for k in FACTORS])
print(f"test duels, winning board rated higher: old card count {roc_auc_score(won, old):.3f}, fit {roc_auc_score(won, test @ best):.3f}, used weights {roc_auc_score(won, test @ used):.3f}")
