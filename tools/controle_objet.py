# -*- coding: utf-8 -*-
"""Contrôle un dossier d'objet Curiosity (modeles/objet, ou une copie adaptée) sans ouvrir Rhino. Mode d'emploi : docs/creer-un-objet.md

    python3 -B tools/controle_objet.py travail/etagere

1. Le code : encodage, écritures refusées par Rhino 7 (IronPython 2.7), calcul sans Rhino, événements protégés, blocs, noms déjà pris.
2. La fiche : ce que lit le moteur, sortes de réglages, valeurs par défaut ; la vraie fenêtre d'options s'ouvre (contrôles factices).
3. La forme, à chaque borne et à chaque choix : maillages fermés, tournés vers l'extérieur, en quadrilatères, à l'échelle du mètre.
4. Le vrai RhinoCommon, si Rhino 9 est installé sur ce Mac (il n'est ni ouvert ni touché, voir tools/hors_rhino.py) : pose dans un
   document en centimètres, réouverture, changement d'un réglage, courbe déplacée. Sinon, l'étape est annoncée comme non passée.
Ce contrôle ne remplace pas un essai dans Rhino : il ne voit ni l'aspect, ni la vraie fenêtre."""
from __future__ import print_function
import ast
import contextlib
import glob
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
RHINO = os.path.join(RACINE, "rhino")
sys.path.insert(0, ICI)

SORTES = ("length", "int", "real", "bool", "color", "string", "choice", "widget", "title")     # celles de gdl_core.OptionsDialog._make
OBLIGATOIRES = ("id", "name", "dialog_title", "general", "tabs", "constrain", "build")
FACES, TRIANGLES = 20000, 8.0           # au plus : faces d'un objet, % de triangles (même seuil que tools/test_quads.py)
PETIT, GRAND = 0.01, 60.0               # mètres : au-delà, l'objet n'est pas écrit en mètres
MENTION = "Bouchaud Architectes"        # à citer dans tout objet fait à partir de modeles/ (LICENCE.md)
SANS_RHINO = ("Rhino", "rhinoscriptsyntax", "scriptcontext", "System", "Eto", "clr", "gdl_core")


# ----------------------------------------------------------------------------
# 1. Le code
# ----------------------------------------------------------------------------
def _importes(arbre):
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield n.lineno, a.name.split(".")[0]
        elif isinstance(n, ast.ImportFrom) and n.module:
            yield n.lineno, n.module.split(".")[0]


def _trop_recent(n):
    """Ce que Python 2.7 ne sait pas lire, ou None."""
    if isinstance(n, ast.JoinedStr):
        return "f-string : écrire \"%s\" % valeur"
    if isinstance(n, ast.AnnAssign) or (isinstance(n, ast.arg) and n.annotation is not None) or getattr(n, "returns", None) is not None:
        return "annotation de type"
    if isinstance(n, (ast.Nonlocal, ast.AsyncFunctionDef, ast.YieldFrom, ast.NamedExpr, ast.Await)):
        return "écriture de Python 3 (%s)" % type(n).__name__
    if isinstance(n, ast.arguments) and (n.kwonlyargs or getattr(n, "posonlyargs", None)):
        return "argument seulement nommé ou seulement positionnel"
    if isinstance(n, ast.Assign) and any(isinstance(e, ast.Starred) for t in n.targets for e in ast.walk(t)):
        return "affectation avec une étoile"
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        if n.func.id == "super" and not n.args:
            return "super() sans argument"
        if n.func.id == "open" and any(k.arg == "encoding" for k in n.keywords):
            return "open(encoding=…) : prendre io.open"
    if isinstance(n, (ast.List, ast.Tuple, ast.Set)) and isinstance(getattr(n, "ctx", ast.Load()), ast.Load) and any(isinstance(e, ast.Starred) for e in n.elts):
        return "liste dépliée avec une étoile"
    if isinstance(n, ast.Dict) and None in n.keys:
        return "dictionnaire déplié avec **"
    if isinstance(n, ast.Raise) and n.cause is not None:
        return "raise … from"
    return None


def code(fichiers):
    """Fautes d'écriture des fichiers .py du dossier."""
    import test_gestionnaires
    out, pris = [], set(os.listdir(RHINO))
    for f in fichiers:
        nom = os.path.basename(f)
        with io.open(f, encoding="utf-8") as s:
            texte = s.read()
        ou = nom + ":%d  "
        try:
            arbre = ast.parse(texte)
        except SyntaxError as ex:
            out.append((ou % (ex.lineno or 0)) + "ne se lit pas : %s" % ex.msg)
            continue
        if any(ord(c) > 127 for c in texte) and not any(re.search(r"coding[:=]", l) for l in texte.split("\n")[:2]):
            out.append((ou % 1) + "accents sans « # -*- coding: utf-8 -*- » sur les deux premières lignes")
        if not any(l.startswith("#") and MENTION in l for l in texte.split("\n")[:6]):
            out.append((ou % 1) + "mention « %s » absente de l'en-tête (LICENCE.md)" % MENTION)
        futurs = [a.name for n in arbre.body if isinstance(n, ast.ImportFrom) and n.module == "__future__" for a in n.names]
        if "division" not in futurs and any(isinstance(n, ast.Div) for n in ast.walk(arbre)):
            out.append((ou % 1) + "division sans « from __future__ import division » : 1 / 2 vaut 0 dans Rhino 7")
        if "print_function" not in futurs and any(isinstance(n, ast.Name) and n.id == "print" for n in ast.walk(arbre)):
            out.append((ou % 1) + "print() sans « from __future__ import print_function »")
        for n in ast.walk(arbre):
            quoi = _trop_recent(n)
            if quoi:
                out.append((ou % getattr(n, "lineno", 1)) + "refusé par Rhino 7 : " + quoi)
        for ligne, m in _importes(arbre):
            if m in ("pathlib", "typing", "dataclasses", "enum", "csv"):
                out.append((ou % ligne) + "module %s : absent de Rhino 7, ou incapable d'y lire des accents" % m)
            if nom.endswith("_plan.py") and m in SANS_RHINO:
                out.append((ou % ligne) + "un module de calcul (*_plan.py) n'importe pas %s" % m)
        out += [(ou % l) + "gestionnaire d'événement sans protege() : %s" % t for l, t in test_gestionnaires.controler(texte, f)]
        for i, l in enumerate(texte.split("\n")):
            if re.search(r"InstanceDefinitions\.(?:Delete|Purge|Compact)|rs\.(?:DeleteBlock|PurgeBlock)", l):
                out.append((ou % (i + 1)) + "un bloc ne s'efface que par gdl_core.effacer_bloc")
        if nom in pris:
            out.append("%s : ce nom de fichier existe déjà dans rhino/" % nom)
    return out


def identifiants_pris():
    """{identifiant: fichier} des objets de Curiosity."""
    out = {}
    for f in glob.glob(os.path.join(RHINO, "*.py")):
        with io.open(f, encoding="utf-8") as s:
            for m in re.finditer(r"^(?:ID|PREFIX) = [\"']([^\"']+)[\"']", s.read(), re.M):
                out[m.group(1).rstrip(":")] = os.path.basename(f)
    return out


# ----------------------------------------------------------------------------
# 2. La fiche et la fenêtre
# ----------------------------------------------------------------------------
def reglages(s):
    return [p for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps] if p.kind != "title"]


def fiche(s, choix):
    """Fautes d'une fiche."""
    out = ["%s : la fiche n'a pas « %s »" % (choix, c) for c in OBLIGATOIRES if c not in s]
    if out:
        return out
    if MENTION not in ((s.get("meta") or {}).get("source") or ""):
        out.append("%s : mention « %s » absente de meta, clé source (LICENCE.md)" % (choix, MENTION))
    noms = [p.name for p in reglages(s)]
    out += ["%s : deux réglages s'appellent « %s »" % (choix, n) for n in sorted(set(noms)) if noms.count(n) > 1]
    for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps]:
        ou = "%s, réglage %s : " % (choix, p.name)
        if p.kind not in SORTES:
            out.append(ou + "sorte « %s » inconnue (possibles : %s)" % (p.kind, ", ".join(SORTES)))
        elif p.kind in ("length", "int", "real"):
            if isinstance(p.default, bool) or not isinstance(p.default, (int, float)):
                out.append(ou + "la valeur par défaut n'est pas un nombre")
            elif (p.lo is not None and p.default < p.lo) or (p.hi is not None and p.default > p.hi):
                out.append(ou + "défaut %s hors de ses bornes (%s à %s)" % (p.default, p.lo, p.hi))
            if p.kind == "length" and (p.lo is None or p.hi is None):
                out.append(ou + "une longueur a un minimum et un maximum, en mètres")
        elif p.kind == "choice" and p.default not in [o[0] for o in p.options]:
            out.append(ou + "le défaut « %s » n'est pas dans options=[(valeur, libellé)]" % p.default)
        elif p.kind == "color" and not (isinstance(p.default, (list, tuple)) and len(p.default) == 3):
            out.append(ou + "une couleur s'écrit [rouge, vert, bleu], de 0 à 255")
    return out


def fenetre(s, vals, choix):
    """Ouvre la vraie fenêtre d'options sur des contrôles factices : elle rend ce qu'on lui a donné."""
    import gdl_core as core
    import gdl_habillage
    dit = io.StringIO()
    try:
        with contextlib.redirect_stdout(dit):
            d = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, 100.0, "cm", s["constrain"], lambda v: [], None, gdl_habillage.pour(s))
            avant = dict(d.values)
            apres = d._apply_constrain()
    except Exception:
        return ["%s : la fenêtre d'options ne s'ouvre pas : %s" % (choix, traceback.format_exc().strip().splitlines()[-1])]
    out = ["%s : la fenêtre dit « %s »" % (choix, l) for l in dit.getvalue().splitlines()[:3]]
    accordes = core._call_constrain(s["constrain"], dict(vals), "")
    for p in reglages(s):
        a, b = vals.get(p.name), accordes.get(p.name)
        if a == b:                      # constrain n'y touche pas : la fenêtre non plus ?
            a, b = avant.get(p.name), apres.get(p.name)
        try:
            egal = abs(float(a) - float(b)) < 6e-4
        except (TypeError, ValueError):
            egal = a == b or p.kind == "color"
        if not egal:
            out.append("%s : %s change sans qu'on y touche (%r, puis %r)" % (choix, p.name, a, b))
    return out


# ----------------------------------------------------------------------------
# 3. La forme
# ----------------------------------------------------------------------------
def essais(s):
    """[(titre, réglages)] : les défauts, chaque borne et chaque choix à son tour, puis tout au plus petit et tout au plus grand."""
    out, mini, maxi = [("par défaut", {})], {}, {}
    for p in reglages(s):
        if p.kind in ("length", "int", "real"):
            for v, tout in ((p.lo, mini), (p.hi, maxi)):
                if v is not None:
                    tout[p.name] = v
                    out.append(("%s = %s" % (p.name, v), {p.name: v}))
        elif p.kind == "choice":
            out += [("%s = %s" % (p.name, v), {p.name: v}) for v, _l in p.options if v != p.default]
        elif p.kind == "bool":
            out.append(("%s = %d" % (p.name, not p.default), {p.name: 0 if p.default else 1}))
    return out + [("tout au minimum", mini), ("tout au maximum", maxi)]


def valeurs(s, exemple, change):
    """Réglages complets d'un essai, contraintes appliquées comme par la fenêtre."""
    import gdl_core as core
    v = dict(core.defaults_of(s["tabs"], s["general"]), **exemple)
    v.update(change)
    return dict(core._call_constrain(s["constrain"], v, next(iter(change), "")))


def forme(s, exemple, choix, traces=()):
    """(fautes, faces par défaut, dimensions par défaut) ; dimensions None si la forme demande Rhino (solides)."""
    import faux_rhino
    out, faces0, dims0 = [], 0, None
    for titre, change in essais(s) + [("autre tracé n° %d" % (i + 1), {"trace": t}) for i, t in enumerate(traces)]:
        ou = "%s, %s : " % (choix, titre)
        try:
            geo = s["build"](valeurs(s, exemple, change))
        except Exception as ex:
            if isinstance(ex, AttributeError) and "faux_rhino" in str(ex):
                return out, 0, None
            t = traceback.extract_tb(ex.__traceback__)[-1]
            out.append(ou + "ne se construit pas : %s: %s (%s, ligne %s)" % (type(ex).__name__, ex, os.path.basename(t[0]), t[1]))
            continue
        if not geo:
            out.append(ou + "build ne rend rien")
            continue
        if any(not isinstance(g, (tuple, list)) or len(g) != 3 for g in geo):
            out.append(ou + "build rend des triplets (géométrie, [r, v, b], nom de la pièce)")
            continue
        m = [g[0] for g in geo if g[0] is not None and g[2] != "guide"]
        if any(not isinstance(g, faux_rhino.Mesh) for g in m):
            return out, 0, None
        n, tri = sum(g.Faces.Count for g in m), sum(g.Faces.TriangleCount for g in m)
        for g, (_g, _c, nom) in zip(m, geo):
            if not g.IsClosed:
                out.append(ou + "la pièce « %s » est un maillage ouvert" % nom)
                break
            if g.Volume() <= 0:
                out.append(ou + "la pièce « %s » est à l'envers : inverser l'ordre des points de ses faces" % nom)
                break
        if n and 100.0 * tri / n > TRIANGLES:
            out.append(ou + "%d %% de triangles : écrire des faces à 4 points, ou gdl_quads.reunir(m)" % (100.0 * tri / n))
        if n > FACES:
            out.append(ou + "%d faces, plus de %d : l'aperçu ne suivra pas" % (n, FACES))
        b = faux_rhino.BoundingBox([p for g in m for p in g.Vertices.l])
        dims = tuple(getattr(b.Max, c) - getattr(b.Min, c) for c in "XYZ")
        if max(dims) > GRAND or max(dims) < PETIT:
            out.append(ou + "%.3f × %.3f × %.3f : hors d'échelle, tout s'écrit en mètres" % dims)
        if not change:
            faces0, dims0 = n, dims
    return out, faces0, dims0


# ----------------------------------------------------------------------------
# 4. Le vrai RhinoCommon
# ----------------------------------------------------------------------------
def vrai_rhino(dossier, moteur=RACINE):
    """(fautes, phrases) ; fautes None si l'étape ne peut pas se passer sur ce poste."""
    import hors_rhino
    if hors_rhino.manque():
        return None, ["introuvable sur ce poste : %s" % hors_rhino.manque()]
    f = os.path.join(tempfile.mkdtemp(), "sortie.json")
    r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "objet.py"), moteur, dossier, f, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(f):
        return ["arrêt du vrai RhinoCommon : %s" % r.stdout.decode("utf-8", "replace").strip()[-1200:]], []
    with io.open(f, encoding="utf-8") as s:
        d = json.load(s)
    return d["fautes"], d["faits"]


def controler(dossier, moteur=RACINE, dire=print):
    """Nombre de fautes d'un dossier d'objet."""
    dossier = os.path.abspath(dossier)
    fichiers = sorted(glob.glob(os.path.join(dossier, "*.py")))
    noms = [os.path.basename(f)[:-3] for f in fichiers]
    modules = [n for n in noms if n.startswith("gdl_")]
    if not modules:
        dire("Aucun module gdl_*.py dans %s" % dossier)
        return 1
    total = []

    def bilan(titre, fautes, dit):
        dire("%-9s %s" % (titre, dit if not fautes else "%d faute(s)" % len(fautes)))
        for x in fautes:
            dire("          FAUTE  " + x)
        total.extend(fautes)
    fautes = code(fichiers)
    fautes += ["%s : il manque essayer.py, à copier de modeles/objet" % os.path.basename(dossier)] if "essayer" not in noms else []
    bilan("Code", fautes, "%d fichiers, lisibles par Rhino 7, 8 et 9" % len(fichiers))
    if any("ne se lit pas" in f for f in fautes):
        return len(total)

    import test_vignettes as TV
    import faux_eto
    import faux_rhino
    if not any(isinstance(x, TV.Remplacant) for x in sys.meta_path):
        sys.meta_path.insert(0, TV.Remplacant())
        faux_eto.installer()
    sys.path[:0] = [dossier, RHINO, RACINE]
    for n in noms:
        sys.modules.pop(n, None)
    import gdl_apercu
    import gdl_catalogue as cat
    import gdl_core
    gdl_apercu.creer = lambda cote=340: None        # pas d'aperçu : la forme est contrôlée à part
    connues, pris = [c for _t, cs in cat.RANGEMENT for c in cs], identifiants_pris()
    fautes, objets = [], []
    for n in modules:
        try:
            m = importlib.import_module(n)
            manque = [a for a in ("ID", "PREFIX", "familles", "spec") if not hasattr(m, a)]
            if manque:
                fautes.append("%s : il manque %s" % (n, ", ".join(manque)))
                continue
            if m.PREFIX != m.ID + ":":
                fautes.append("%s : PREFIX doit être ID + \":\"" % n)
            if m.ID in pris:
                fautes.append("%s : l'identifiant « %s » est déjà celui de rhino/%s" % (n, m.ID, pris[m.ID]))
            for c, fams in m.familles().items():
                if c not in connues:
                    fautes.append("%s : catégorie « %s » inconnue (possibles : %s)" % (n, c, ", ".join(connues)))
                for e in [e for es in fams.values() for e in es]:
                    s = m.spec(e[1][len(m.PREFIX):]) if e[1].startswith(m.PREFIX) else None
                    if s is None:
                        fautes.append("%s : le choix « %s » n'a pas de fiche" % (n, e[1]))
                        continue
                    f = fiche(s, e[1])
                    attendu = m.ID if "creer" in s else e[1]
                    if s.get("id") != attendu:
                        f.append("%s : « id » vaut « %s », attendu « %s »" % (e[1], s.get("id"), attendu))
                    exemple = getattr(m, "EXEMPLE", {})
                    if not f:
                        try:
                            valeurs(s, exemple, {})
                        except Exception as ex:
                            f.append("%s : constrain échoue sur les défauts : %s: %s%s" % (e[1], type(ex).__name__, ex, "" if exemple else
                                     " (réglage relevé sur la géométrie ? le donner dans EXEMPLE)"))
                    if not f:
                        f = fenetre(s, dict(gdl_core.defaults_of(s["tabs"], s["general"]), **exemple), e[1])
                        objets.append((e[1], s, exemple, getattr(m, "AUTRES_TRACES", ())))
                    fautes += f
        except Exception:
            fautes.append("%s : %s" % (n, " / ".join(l.strip() for l in traceback.format_exc().strip().splitlines()[-3:])))
    bilan("Fiche", fautes, "%d entrée(s), fenêtre d'options comprise : %s" % (len(objets), ", ".join(o[0] for o in objets)))

    for n in noms:                                  # la géométrie factice, pour les modules du dossier seulement
        if n in sys.modules and hasattr(sys.modules[n], "rg"):
            sys.modules[n].rg = faux_rhino
    fautes, dits = [], []
    for choix, s, exemple, traces in objets:
        f, n, dims = forme(s, exemple, choix, traces)
        fautes += f
        dits.append("%s %s" % (choix, "%d faces, %.2f × %.2f × %.2f m" % ((n,) + dims) if dims else "se juge avec Rhino (solides)"))
    bilan("Forme", fautes, " ; ".join(dits) or "rien à contrôler")
    if total:
        dire("\n%d faute(s) à corriger. L'essai avec RhinoCommon attend qu'il n'y en ait plus." % len(total))
        return len(total)
    fautes, faits = vrai_rhino(dossier, moteur)
    if fautes is None:
        dire("%-9s NON PASSÉ, %s" % ("Rhino", faits[0]))
    else:
        bilan("Rhino", fautes, "RhinoCommon, sans ouvrir Rhino")
        for x in faits:
            dire("          " + x)
    dire("\n%s" % ("%d faute(s) à corriger." % len(total) if total else "Aucune faute. Reste à voir dans Rhino : l'aspect et la fenêtre."))
    return len(total)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("Usage : python3 -B tools/controle_objet.py <dossier de l'objet>")
    sys.exit(1 if controler(sys.argv[1]) else 0)
