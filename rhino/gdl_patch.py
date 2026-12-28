# -*- coding: utf-8 -*-
"""Modulation « à la VCV Rack » : un patch de modules reliés par des câbles (docs/modulation.md, §12).

    patch = {"actif": 1, "version": 2,
             "modules": [{"id": "lfo1", "type": "lfo", "nom": "LFO 1", "params": {"freq": 2.0, ...}}, ...],
             "cables":  [{"de": ["lfo1", "sin"], "vers": ["lfo2", "freq"], "att": 0.5}, ...],
             "cibles":  {"poteau/echelle_z": {"min": None, "max": None, "pas": 0, "remplacer": 0}, ...}}

- Chaque module a des SORTIES et des ENTRÉES. Tout réglage (bouton) d'un module est aussi une entrée :
  sa valeur = bouton + somme des câbles qui y arrivent (comme l'entrée CV à côté d'un bouton de VCV).
- Un câble va de n'importe quelle sortie à n'importe quelle entrée ; « att » est son atténuverteur
  (-1 inverse, 0.5 moitié, 2 double…). Plusieurs câbles sur une entrée s'additionnent.
- Le module « objet » (id "objet") est la sortie du patch vers l'objet : une entrée par paramètre d'un
  élément, nommée « rôle/paramètre » (« */paramètre » : tous les rôles). Les réglages de chaque cible
  (bornes, arrondi, remplacer, couleurs) sont dans patch["cibles"]. Valeur = base + entrée (additif).
- Le module « position » donne u, v, i, j, x, y, z : c'est le « temps » du patch. Les modules qui ont
  une mémoire (échantillonneur-bloqueur, séquenceur, slew) relisent leur entrée en amont le long de u.
- Boucle de câbles : le câble qui ferme la boucle donne 0 (VCV la décale d'un échantillon).

Évaluation en Python pur (tools/test_modulation.py) ; IronPython 2.7 et Python 3.
"""
from __future__ import division, print_function, absolute_import
import math, json, random

OBJET, POSITION = "objet", "position"
COULEUR = "couleur"
N_ECH = 128  # échantillons le long de u pour les modules à mémoire

# type -> (libellé, réglages {nom: défaut}, entrées sans bouton, sorties)
TYPES = {
    "position":   ("Position (u, v)", {}, [], ["u", "v", "i", "j", "x", "y", "z"]),
    "lfo":        ("LFO", {"freq": 2.0, "phase": 0.0, "largeur": 0.5, "bipolaire": 1}, ["pos"],
                   ["sin", "tri", "scie", "carre"]),
    "courbe":     ("Courbe dessinée", {"points": "0:0 0.5:1 1:0"}, ["x"], ["out"]),
    "bruit":      ("Bruit", {"echelle": 0.25, "graine": 1, "octaves": 1, "bipolaire": 1}, ["x", "y"], ["out"]),
    "attracteur": ("Attracteur", {"x": 0.0, "y": 0.0, "z": 0.0, "rayon": 2.0, "douce": 1}, [], ["out"]),
    "formule":    ("Formule", {"expression": "cos(2*pi*u)"}, ["a", "b", "c"], ["out"]),
    "mixeur":     ("Mixeur", {"g1": 1.0, "g2": 1.0, "g3": 1.0, "g4": 1.0}, ["in1", "in2", "in3", "in4"], ["out"]),
    "attenuverteur": ("Atténuverteur", {"gain": 1.0, "decalage": 0.0}, ["in"], ["out"]),
    "sh":         ("Échantillonneur-bloqueur", {"tous": 3}, ["in", "trig"], ["out"]),
    "horloge":    ("Horloge", {"tous": 2, "decalage": 0}, [], ["gate", "rampe"]),
    "sequenceur": ("Séquenceur 8 pas", dict([("pas%d" % k, float(k % 2)) for k in range(1, 9)] + [("longueur", 8)]),
                   ["horloge"], ["out"]),
    "slew":       ("Lissage (slew)", {"montee": 0.1, "descente": 0.1}, ["in"], ["out"]),
    "quantifieur": ("Quantifieur", {"pas": 0.25}, ["in"], ["out"]),
}
TEXTES = set(["points", "expression"])
ORDRE = ["position", "lfo", "courbe", "bruit", "attracteur", "formule", "mixeur", "attenuverteur",
         "sh", "horloge", "sequenceur", "slew", "quantifieur"]  # ordre du menu « Ajouter un module »  # réglages texte : pas d'entrée câblable


def vide():
    return {"actif": 0, "version": 2, "modules": [], "cables": [], "cibles": {}}


def lire(v):
    """Patch (dict ou JSON) ; un réglage de la première version (modules + liens) est converti."""
    if isinstance(v, (str, type(u""))):
        try:
            v = json.loads(v) if v.strip() else None
        except ValueError:
            v = None
    if not isinstance(v, dict):
        return vide()
    if v.get("version") != 2:
        return depuis_v1(v)
    out = vide()
    out["actif"] = 1 if v.get("actif") else 0
    out["modules"] = [dict(m) for m in v.get("modules") or [] if isinstance(m, dict)]
    out["cables"] = [dict(c) for c in v.get("cables") or [] if isinstance(c, dict)]
    out["cibles"] = dict(v.get("cibles") or {})
    for cle in ("liste", "pos_objet"):  # vue liste d'avant le passage en patch ; place du module Objet
        if v.get(cle) is not None:
            out[cle] = v[cle]
    return out


def entrees(typ):
    """Entrées câblables d'un type de module : ses réglages numériques puis ses entrées propres."""
    _l, reglages, propres, _s = TYPES.get(typ, ("", {}, [], []))
    return [n for n in sorted(reglages) if n not in TEXTES] + list(propres)


def sorties(typ):
    return list(TYPES.get(typ, ("", {}, [], []))[3])


def nouveau_module(typ, existants=()):
    ids = set(m.get("id") for m in existants)
    n = 1
    while "%s%d" % (typ, n) in ids:
        n += 1
    lab = TYPES[typ][0]
    return {"id": "%s%d" % (typ, n), "type": typ, "nom": "%s %d" % (lab, n), "params": dict(TYPES[typ][1])}


# ----------------------------------------------------------------------------
# Évaluation
# ----------------------------------------------------------------------------
class _Ctx(object):
    __slots__ = ("u", "v", "i", "j", "p")

    def __init__(self, u, v, i, j, p):
        self.u, self.v, self.i, self.j, self.p = float(u), float(v), int(i), int(j), p

    def cle(self):
        return (round(self.u, 9), round(self.v, 9), self.i, self.j)

    def a(self, u):
        """Même élément, déplacé en u (pour relire une entrée en amont) ; i suit u."""
        i = int(round(self.i * u / self.u)) if self.u > 1e-12 else 0
        return _Ctx(u, self.v, i, self.j, None)


def _bruit1(x, graine):
    x0 = int(math.floor(x))
    a = random.Random(graine * 1000003 + x0 * 7919).random()
    b = random.Random(graine * 1000003 + (x0 + 1) * 7919).random()
    t = x - x0
    t = t * t * (3 - 2 * t)
    return a + (b - a) * t


def _bruit2(x, y, graine):
    x0, y0 = int(math.floor(x)), int(math.floor(y))

    def h(ix, iy):
        return random.Random(graine * 1000003 + ix * 7919 + iy * 104729).random()
    tx, ty = x - x0, y - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = h(x0, y0) + (h(x0 + 1, y0) - h(x0, y0)) * tx
    b = h(x0, y0 + 1) + (h(x0 + 1, y0 + 1) - h(x0, y0 + 1)) * tx
    return a + (b - a) * ty


class Patch(object):
    def __init__(self, patch):
        self.patch = lire(patch)
        self.modules = dict((m.get("id"), m) for m in self.patch["modules"])
        self.vers = {}  # (module, entrée) -> [câbles]
        for c in self.patch["cables"]:
            try:
                (dm, ds), (vm, ve) = c["de"], c["vers"]
            except (KeyError, TypeError, ValueError):
                continue
            self.vers.setdefault((vm, ve), []).append(c)
        self._memo, self._pile = {}, set()

    # -- entrées
    def branche(self, mid, port):
        return bool(self.vers.get((mid, port)))

    def entree(self, mid, port, ctx, defaut=0.0):
        """Somme des câbles qui arrivent sur l'entrée (atténuverteur compris) ; défaut si aucun."""
        cs = self.vers.get((mid, port))
        if not cs:
            return defaut
        tot = 0.0
        for c in cs:
            tot += float(c.get("att", 1.0) if c.get("att") is not None else 1.0) * self.sortie(c["de"][0], c["de"][1], ctx)
        return tot

    def reglage(self, m, nom, ctx):
        """Bouton + câbles sur son entrée."""
        v = m.get("params", {}).get(nom, TYPES.get(m.get("type"), ("", {}, [], []))[1].get(nom, 0.0))
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 0.0
        return v + self.entree(m["id"], nom, ctx, 0.0)

    # -- sorties
    def sortie(self, mid, port, ctx):
        cle = (mid, port, ctx.cle())
        if cle in self._memo:
            return self._memo[cle]
        if (mid, port) in self._pile:  # boucle : le câble qui la ferme donne 0
            return 0.0
        self._pile.add((mid, port))
        try:
            m = self.modules.get(mid)
            x = self._calcule(m, port, ctx) if m is not None else 0.0
        except Exception:
            x = 0.0
        finally:
            self._pile.discard((mid, port))
        self._memo[cle] = x
        return x

    def _amont(self, mid, port, ctx):
        """Valeurs de l'entrée le long de u, de 0 à ctx.u (N_ECH pas) : [(u, valeur)]."""
        n = max(1, int(math.ceil(ctx.u * N_ECH)))
        return [(ctx.u * k / n, self.entree(mid, port, ctx.a(ctx.u * k / n))) for k in range(n + 1)]

    def _calcule(self, m, port, ctx):
        t, mid, P = m.get("type"), m["id"], m.get("params", {})
        r = lambda n: self.reglage(m, n, ctx)
        if t == "position":
            q = ctx.p or (0.0, 0.0, 0.0)
            return {"u": ctx.u, "v": ctx.v, "i": ctx.i, "j": ctx.j, "x": q[0], "y": q[1], "z": q[2]}.get(port, 0.0)
        if t == "lfo":
            pos = self.entree(mid, "pos", ctx, ctx.u)
            x = pos * r("freq") + r("phase")
            f = {"sin": 0.5 + 0.5 * math.sin(2 * math.pi * x), "tri": 1.0 - abs(2.0 * (x % 1.0) - 1.0),
                 "scie": x % 1.0, "carre": 1.0 if (x % 1.0) < r("largeur") else 0.0}.get(port, 0.0)
            return 2.0 * f - 1.0 if P.get("bipolaire") else f
        if t == "courbe":
            import gdl_modulation as M
            R = M._R()
            return R._interpole(R.graphe(P.get("points")), self.entree(mid, "x", ctx, ctx.u))
        if t == "bruit":
            e = max(1e-6, r("echelle"))
            x, y = self.entree(mid, "x", ctx, ctx.u), self.entree(mid, "y", ctx, ctx.v)
            g = int(r("graine"))
            f, amp, tot = 0.0, 1.0, 0.0
            for o in range(max(1, int(r("octaves")))):
                f += amp * _bruit2(x / e * 2 ** o, y / e * 2 ** o, g + o)
                tot += amp
                amp *= 0.5
            f /= tot
            return 2.0 * f - 1.0 if P.get("bipolaire") else f
        if t == "attracteur":
            c = (r("x"), r("y"), r("z"))
            q = ctx.p if ctx.p is not None else (ctx.u, ctx.v, 0.0)
            d = math.sqrt(sum((q[k] - c[k]) ** 2 for k in range(3)))
            f = min(1.0, d / max(1e-9, r("rayon")))
            if P.get("douce"):
                f = f * f * (3 - 2 * f)
            return 1.0 - f
        if t == "formule":
            import gdl_modulation as M
            q = ctx.p or (0.0, 0.0, 0.0)
            return M.formule(P.get("expression"), ctx.u, ctx.v, ctx.i, ctx.j, q,
                             {"a": self.entree(mid, "a", ctx), "b": self.entree(mid, "b", ctx),
                              "c": self.entree(mid, "c", ctx)})
        if t == "mixeur":
            return sum(r("g%d" % k) * self.entree(mid, "in%d" % k, ctx) for k in range(1, 5))
        if t == "attenuverteur":
            return r("gain") * self.entree(mid, "in", ctx) + r("decalage")
        if t == "horloge":
            n = max(1, int(round(r("tous"))))
            k = ctx.i - int(round(r("decalage")))
            if port == "rampe":
                return (k % n) / float(n)
            return 1.0 if k % n == 0 else 0.0
        if t == "sh":
            if not self.branche(mid, "trig"):  # horloge interne : tous les N éléments
                n = max(1, int(round(r("tous"))))
                i0 = ctx.i - ctx.i % n
                return self.entree(mid, "in", _Ctx(ctx.u * i0 / ctx.i if ctx.i else 0.0, ctx.v, i0, ctx.j, None)
                                   if i0 != ctx.i else ctx)
            ech = self._amont(mid, "trig", ctx)
            u0, avant = 0.0, 0.0
            for u, g in ech:  # dernier front montant
                if g > 0.5 and avant <= 0.5:
                    u0 = u
                avant = g
            return self.entree(mid, "in", ctx.a(u0) if abs(u0 - ctx.u) > 1e-12 else ctx)
        if t == "sequenceur":
            L = max(1, min(8, int(round(r("longueur")))))
            if self.branche(mid, "horloge"):
                fronts, avant = -1, 0.0
                for _u, g in self._amont(mid, "horloge", ctx):
                    if g > 0.5 and avant <= 0.5:
                        fronts += 1
                    avant = g
                pas = max(0, fronts) % L
            else:  # un pas par élément
                pas = ctx.i % L
            return r("pas%d" % (pas + 1))
        if t == "slew":
            ech = self._amont(mid, "in", ctx)
            y = ech[0][1]
            mo, de = max(1e-6, r("montee")), max(1e-6, r("descente"))
            for (u0, _x0), (u1, x1) in zip(ech, ech[1:]):
                du = u1 - u0
                if x1 > y:
                    y = min(x1, y + du / mo)
                else:
                    y = max(x1, y - du / de)
            return y
        if t == "quantifieur":
            pas = r("pas")
            x = self.entree(mid, "in", ctx)
            return round(x / pas) * pas if pas > 0 else x
        return 0.0

    # -- vers l'objet
    def appliquer(self, role, vals, u, v=0.0, i=0, j=0, p=None, base=None):
        out = dict(vals or {})
        if not self.patch["actif"]:
            return out
        self._memo = {}
        ctx = _Ctx(u, v, i, j, p)
        ports = set(ve for (vm, ve) in self.vers if vm == OBJET)
        apports = {}
        for port in ports:
            r, _s, param = port.partition("/")
            if r not in ("*", "", role) or not param:
                continue
            apports[param] = apports.get(param, 0.0) + self.entree(OBJET, port, ctx)
            reg = dict(self.patch["cibles"].get(port) or {})
            apports.setdefault(("reg", param), []).append(reg)
        import gdl_modulation as M
        for param, x in list(apports.items()):
            if isinstance(param, tuple):
                continue
            regs = apports[("reg", param)]
            if param == COULEUR:
                reg = regs[0]
                out[COULEUR] = M._melange(reg.get("couleur_a") or [0, 0, 0], reg.get("couleur_b") or [255, 255, 255], x)
                continue
            if any(g.get("remplacer") for g in regs):
                b = 0.0
            elif param in out:
                b = float(out[param])
            elif param in M.NEUTRES:
                b = M.NEUTRES[param]
            else:
                bv = base(role, param) if base is not None else None
                b = float(bv) if bv is not None else 0.0
            y = b + x
            for g in regs:
                y = M._borne(y, g)
            out[param] = round(M.garde_fou(param, y), 6)
        return out


# ----------------------------------------------------------------------------
# Première version (modules + liens) -> patch
# ----------------------------------------------------------------------------
_V1 = {"lfo": "lfo", "courbe": "courbe", "bruit": "bruit", "attracteur": "attracteur", "formule": "formule"}


def depuis_v1(mod):
    """Réglage de la première version (gdl_modulation : modules + liens) -> patch équivalent.
    Un lien devient un câble (atténuverteur = profondeur) vers l'entrée « rôle/paramètre » de l'objet ;
    le décalage, un câble depuis une formule constante."""
    out = vide()
    out["actif"] = 1 if mod.get("actif") else 0
    ids = {}
    pos = None
    for m in mod.get("modules") or []:
        t = m.get("type")
        nid = "m%d" % (len(out["modules"]) + 1)
        ids[m.get("nom")] = (nid, t, m)
        if t == "lfo":
            nm = {"id": nid, "type": "lfo", "nom": m.get("nom"), "params": {
                "freq": m.get("periodes", 1.0), "phase": m.get("phase", 0.0), "largeur": m.get("largeur", 0.5),
                "bipolaire": m.get("bipolaire", 0)}}
            if m.get("forme") == "lisse":
                e = "bruit1(%s*%r + %r, %d)" % ("v" if m.get("axe") == "v" else "u", float(m.get("periodes", 1.0)),
                                                 float(m.get("phase", 0.0)), int(m.get("graine", 1)))
                nm = {"id": nid, "type": "formule", "nom": m.get("nom"),
                      "params": {"expression": "2*%s - 1" % e if m.get("bipolaire") else e}}
            elif m.get("axe") == "v":
                if pos is None:
                    pos = {"id": "pos", "type": POSITION, "nom": "Position", "params": {}}
                    out["modules"].append(pos)
                out["cables"].append({"de": ["pos", "v"], "vers": [nid, "pos"], "att": 1.0})
        elif t == "courbe":
            nm = {"id": nid, "type": "courbe", "nom": m.get("nom"), "params": {"points": m.get("points")}}
            if m.get("axe") == "v":
                if pos is None:
                    pos = {"id": "pos", "type": POSITION, "nom": "Position", "params": {}}
                    out["modules"].append(pos)
                out["cables"].append({"de": ["pos", "v"], "vers": [nid, "x"], "att": 1.0})
            if m.get("bipolaire"):
                nm = _bipolaire(out, nm)
        elif t == "bruit":
            nm = {"id": nid, "type": "bruit", "nom": m.get("nom"), "params": {
                "echelle": m.get("echelle", 0.25), "graine": m.get("graine", 1), "octaves": m.get("octaves", 1),
                "bipolaire": m.get("bipolaire", 0)}}
        elif t == "attracteur":
            nm = {"id": nid, "type": "attracteur", "nom": m.get("nom"), "params": {
                "x": m.get("x", 0.0), "y": m.get("y", 0.0), "z": m.get("z", 0.0), "rayon": m.get("rayon", 1.0),
                "douce": m.get("douce", 0)}}
            if m.get("inverser"):
                nm = _formule_de(out, nm, "1 - a")
            if m.get("bipolaire"):
                nm = _bipolaire(out, nm)
        else:  # rampe, pas, formule : une formule équivalente
            import gdl_modulation as M
            if t == "rampe":
                e = {"u": "u", "v": "v", "1-u": "1 - u", "diagonale": "(u + v) / 2"}.get(
                    m.get("rampe"), "min(1, hypot(u - 0.5, v - 0.5) / sqrt(0.5))")
            elif t == "pas":
                vals = [float(x) for x in (m.get("valeurs") or "0").replace(",", " ").replace(";", " ").split()
                        if _nombre(x)] or [0.0]
                e = "%r[%s %% %d]" % (vals, "j" if m.get("axe") == "v" else "i", len(vals))
            else:
                e = m.get("expression") or "0"
            if t != "formule" and t != "pas" and m.get("bipolaire"):
                e = "2*(%s) - 1" % e
            nm = {"id": nid, "type": "formule", "nom": m.get("nom"), "params": {"expression": e}}
        out["modules"].append(nm)
        ids[m.get("nom")] = (nm["id"], nm["type"], m)
    port_sortie = {"lfo": None, "courbe": "out", "bruit": "out", "attracteur": "out", "formule": "out"}
    for l in mod.get("liens") or []:
        if l.get("module") not in ids or not l.get("param"):
            continue
        nid, t, m = ids[l["module"]]
        ps = {"sinus": "sin", "triangle": "tri", "carre": "carre", "scie": "scie"}.get(m.get("forme"), "sin") \
            if t == "lfo" else "out"
        cible = "%s/%s" % (l.get("role") or "*", l["param"])
        out["cables"].append({"de": [nid, ps], "vers": [OBJET, cible], "att": float(l.get("profondeur", 1.0))})
        if float(l.get("decalage") or 0.0):
            cid = "c%d" % (len(out["modules"]) + 1)
            out["modules"].append({"id": cid, "type": "formule", "nom": "Décalage",
                                   "params": {"expression": repr(float(l["decalage"]))}})
            out["cables"].append({"de": [cid, "out"], "vers": [OBJET, cible], "att": 1.0})
        reg = out["cibles"].setdefault(cible, {})
        for k in ("min", "max", "pas", "remplacer", "couleur_a", "couleur_b"):
            if l.get(k) not in (None, "", 0, 0.0) or k not in reg:
                reg[k] = l.get(k)
    return out


def _nombre(x):
    try:
        float(x)
        return True
    except ValueError:
        return False


def _formule_de(out, nm, expr):
    """Ajoute nm au patch et le fait suivre d'une formule expr(a) : rend la formule, qui prend sa
    place (les câbles déjà posés vers les entrées de nm restent sur nm)."""
    out["modules"].append(nm)
    f = {"id": "%s_f%d" % (nm["id"], len(out["modules"])), "type": "formule", "nom": nm.get("nom"),
         "params": {"expression": expr}}
    out["cables"].append({"de": [nm["id"], "out"], "vers": [f["id"], "a"], "att": 1.0})
    return f


def _bipolaire(out, nm):
    return _formule_de(out, nm, "2*a - 1")
