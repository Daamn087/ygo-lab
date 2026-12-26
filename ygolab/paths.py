from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"          # downloaded, never committed
SCRIPTS = DATA / "scripts"    # ProjectIgnis/CardScripts
CDB = DATA / "cdb"            # ProjectIgnis/BabelCDB
DELTA = DATA / "delta"        # ProjectIgnis/DeltaBagooska, has the engine library
DIST = DATA / "dist"          # ProjectIgnis/Distribution, only the texts
LFLISTS = DATA / "lflists"
CARDS = DATA / "cards.json"   # YGOPRODeck
RULINGS_CACHE = DATA / "rulings"
DECKS = ROOT / "decks"
RULINGS = ROOT / "rulings"
SETS = ROOT / "sets"
UPCOMING = SETS / "upcoming.json"  # announced TCG sets that the card data does not know yet
