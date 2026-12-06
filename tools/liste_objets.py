import sys, os, re, csv, json, unicodedata
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gdl import Library, Interpreter
# Garde-corps : dans le périmètre (assemblés le long d'une courbe par rhino/gdl_garde_corps.py).
# Portes et fenêtres de la bibliothèque 27 : dans le périmètre (posées dans un mur, rhino/gdl_mur.py).
# « stair » écarte aussi hsf/Stair and Railing ; « doors and windows » : doublon anglais Archicad 28 ;
# châssis de toit : hébergés par un toit.
HORS = ("escalier", "stair", "doors and windows", "châssis de toit", "mur-rideau", "curtain")
lib = Library(["hsf"], cache_file="cache/index.json")
def clean(n): return n[:-3] if n.endswith(" 27") else n
A, B = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 10**6)
rows = []
for p in sorted(lib.objects(), key=lambda q: q.path)[A:B]:
    low = unicodedata.normalize("NFC", p.path).lower()
    if any(h in low for h in HORS): continue
    parts = unicodedata.normalize("NFC", p.path).split("/")
    cat = clean(parts[-2]); nom = clean(unicodedata.normalize("NFC", p.name))
    m = re.match(r"^(.*?)\s+(\d+[A-Za-z]?)$", nom)
    fam, var = (m.group(1), m.group(2)) if m else (nom, "")
    try:
        sc = Interpreter(lib).run_part(p)
        n = len(sc.shapes); cuts = sum(1 for s in sc.shapes if s.cuts)
        cmds = ", ".join(sorted(sc.report["commands"])); err = len(sc.report["errors"])
    except Exception as ex:
        n, cuts, cmds, err = 0, 0, "CRASH " + str(ex)[:50], 1
    sec = parts[3] if len(parts) > 4 else parts[0]
    rows.append([clean(re.sub(r"^\d+(\.\d+)?\s*", "", sec)), cat, fam, var, unicodedata.normalize("NFC", p.name), n, cuts, cmds, err])
if len(sys.argv) > 2:
    json.dump(rows, open("cache/liste_%d.json" % A, "w")); print(len(rows)); sys.exit()
for fn in sorted(os.listdir("cache")):
    if fn.startswith("liste_") and fn.endswith(".json"): rows += json.load(open("cache/" + fn))
rows.sort(key=lambda r: (r[0], r[1], r[2], len(r[3]), r[3]))
with open("cache/liste_objets.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["N°", "Section", "Catégorie", "Famille", "Variante", "Nom Archicad", "Formes", "Formes coupées", "Commandes non gérées", "Erreurs", "Statut", "Type de bug", "Observations"])
    for i, r in enumerate(rows, 1): w.writerow([i] + r + ["", "", ""])
print(len(rows))
