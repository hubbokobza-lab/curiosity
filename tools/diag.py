"""Diagnostic de la bibliothèque : exécute tous les objets, trie pertinents / écartés,
classe les bugs, et écrit diag.html à la racine.

    python3 -B tools/diag.py            # relance le batch (~40 s) puis écrit diag.html
    python3 -B tools/diag.py --cache    # réutilise cache/diag.json

Niveaux (gdl/niveau.py) : Essentiel, Avancé, Écarté. Exceptions : tri_manuel.csv (Nom;Décision;Motif).
Suivi des corrections : suivi.csv (colonnes Nom;Statut;Note), Statut = Corrigé / En cours / Validé Rhino.
"""
import glob, sys, os, re, json, csv, time, datetime, unicodedata, html

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
os.chdir(ROOT)

# Garde-corps : dans le périmètre (assemblés le long d'une courbe par rhino/gdl_garde_corps.py).
# Portes et fenêtres de la bibliothèque 27 : dans le périmètre (posées dans un mur, rhino/gdl_mur.py).
# « stair » écarte aussi hsf/Stair and Railing ; « doors and windows » : doublon anglais Archicad 28 ;
# châssis de toit : hébergés par un toit.
HORS = ("escalier", "stair", "doors and windows", "châssis de toit", "mur-rideau", "curtain")
FRAC = re.compile(r"\d+\s*/\s*\d+(\.\d+)?\"")
CTX = ("wall_", "wido_", "roof", "opening")
# Objets réellement grands (> 20 m) : pas de signal « taille suspecte »
GRANDS = ("Terrain", "Eolienne", "Evénements sport", "Piste de bowling", "Rampe droite")

# Niveau (Essentiel / Avancé / Écarté) : voir gdl/niveau.py, partagé avec le sélecteur Rhino.
from gdl.niveau import niveau


def clean(n):
    n = unicodedata.normalize("NFC", n)
    return n[:-3] if n.endswith(" 27") else n


def run_batch():
    from gdl import Library, Interpreter, bbox_of
    lib = Library(["hsf"] + sorted(glob.glob("editeurs/*/hsf")), cache_file="cache/index.json")
    out = []
    for p in sorted(lib.objects(), key=lambda q: q.path):
        t = time.time()
        rec = {"name": unicodedata.normalize("NFC", p.name), "path": unicodedata.normalize("NFC", p.path)}
        try:
            sc = Interpreter(lib).run_part(p)
            rec["shapes"] = len(sc.shapes)
            rec["cuts"] = sum(1 for s in sc.shapes if s.cuts)
            rec["kinds"] = dict(sc.count_by_kind())
            rec["bbox"] = bbox_of(sc.shapes)
            r = sc.report
            for k in ("commands", "functions", "variables", "macros"):
                rec[k] = dict(r[k]) if isinstance(r[k], dict) else {n: 1 for n in r[k]}
            rec["errors"] = list(r["errors"])[:10]
            rec["nerr"] = len(r["errors"])
        except Exception as ex:
            rec["crash"] = repr(ex)[:200]
        rec["t"] = round(time.time() - t, 3)
        text = ""
        for f in ("1d.gdl", "3d.gdl"):
            text += p.script(f) or ""
        rec["frac"] = bool(FRAC.search(re.sub(r"!.*", "", text)))
        out.append(rec)
    json.dump(out, open("cache/diag.json", "w"), default=str, ensure_ascii=False)
    return out


def read_csv(fn, key="Nom"):
    if not os.path.exists(fn):
        return {}
    with open(fn, encoding="utf-8-sig") as f:
        sample = f.read(2048); f.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=";,")
        return {unicodedata.normalize("NFC", r[key]).strip(): r for r in csv.DictReader(f, dialect=dialect)}


def classify(rec):
    parts = rec["path"].split("/")
    cat = clean(parts[-2])
    sec = parts[3] if len(parts) > 4 else parts[0]
    sec = clean(re.sub(r"^\d+(\.\d+)?\s*", "", sec))
    sous = clean(re.sub(r"^\d+(\.\d+)?\s*", "", parts[4] if len(parts) > 5 else parts[3]))
    name = clean(rec["name"])
    low = rec["path"].lower()
    if any(h in low for h in HORS):
        return None
    # --- niveau
    dec, why = niveau(rec["path"])
    if dec == "Supprimé":
        return None
    if dec == "Essentiel" and any(v.startswith(CTX) for v in rec.get("variables", {})):
        why = "Lit le contexte Archicad (mur / ouverture)"
    # --- bugs
    bugs = []  # (gravité, code, détail)
    bb = rec.get("bbox")
    size = max((abs(v) for pt in bb for v in pt), default=0) if bb else 0
    if rec.get("crash"):
        bugs.append((3, "crash", rec["crash"]))
    if not rec.get("shapes"):
        bugs.append((3, "vide", "Aucune forme 3D produite"))
    if size > 20 and not name.startswith(GRANDS):
        bugs.append((2, "échelle", "Taille suspecte : %.0f m" % size))
    cmds = {k: v for k, v in rec.get("commands", {}).items() if not k.startswith("statut:")}
    stat = [k.split(": ")[-1] for k in rec.get("commands", {}) if k.startswith("statut:")]
    if cmds:
        bugs.append((2, "commande", "Non gérées : " + ", ".join(sorted(cmds))))
    if stat:
        bugs.append((2, "statut", "Code d'état de polygone non géré : " + ", ".join(stat)))
    if rec.get("nerr"):
        errs = sorted(set(e.split(" : ", 1)[-1] for e in rec.get("errors", [])))
        bugs.append((2, "erreur", "%d erreur(s) : %s" % (rec["nerr"], " ; ".join(errs)[:160])))
    if bb and rec.get("shapes"):
        flat = [i for i in range(3) if abs(bb[1][i] - bb[0][i]) < 1e-6]
        surfaces = set(rec.get("kinds", {})) <= {"poly", "plane", "picture"}  # tapis, image : plat voulu
        if flat and not surfaces:
            bugs.append((2, "plat", "Géométrie plate sur l'axe " + "XYZ"[flat[0]]))
    if rec.get("macros"):
        bugs.append((1, "macro", "Macro introuvable : " + ", ".join(rec["macros"])))
    vs = [v for v in rec.get("variables", {}) if not v.startswith(("symb_",))]
    if any(v.startswith("symb_") for v in rec.get("variables", {})):
        bugs.append((1, "globale", "Globale Archicad non définie (symb_mirrored…)"))
    if vs:
        bugs.append((1, "variable", "Variables non résolues : " + ", ".join(vs[:6]) + ("…" if len(vs) > 6 else "")))
    fs = rec.get("functions", {})
    if fs:
        bugs.append((1, "fonction", "Fonctions non gérées : " + ", ".join(sorted(fs))))
    grav = max((b[0] for b in bugs), default=0)
    return {"sec": sec, "cat": cat, "nom": name, "dec": dec, "why": why,
            "formes": rec.get("shapes", 0), "coupes": rec.get("cuts", 0),
            "taille": round(size, 2), "grav": grav, "bugs": bugs,
            "kinds": rec.get("kinds", {})}


def main():
    data = json.load(open("cache/diag.json")) if "--cache" in sys.argv and os.path.exists("cache/diag.json") else run_batch()
    suivi = read_csv("suivi.csv")
    rows, hors = [], 0
    for rec in data:
        r = classify(rec)
        if r is None:
            hors += 1
            continue
        s = suivi.get(rec["name"]) or suivi.get(r["nom"])
        r["suivi"] = (s or {}).get("Statut", "").strip()
        r["note"] = (s or {}).get("Note", "").strip()
        rows.append(r)
    rows.sort(key=lambda r: (r["sec"], r["cat"], r["nom"]))
    tpl = open(os.path.join(ROOT, "tools", "diag_template.html"), encoding="utf-8").read()
    meta = {"date": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), "total": len(data), "hors": hors}
    out = tpl.replace("/*DATA*/null", json.dumps(rows, ensure_ascii=False)).replace("/*META*/null", json.dumps(meta, ensure_ascii=False))
    open("diag.html", "w", encoding="utf-8").write(out)
    print("diag.html :", len(rows), "objets dans le périmètre,", hors, "hors périmètre")


if __name__ == "__main__":
    main()
