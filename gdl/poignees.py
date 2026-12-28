# -*- coding: utf-8 -*-
"""Poignées éditables d'un objet GDL, lues dans ses HOTSPOT (3D) et HOTSPOT2 (2D).

Dans Archicad, une poignée rose est un triplet de hotspots qui portent le même paramètre :
  longueur : 1 = base, 2 = mobile, 3 = référence (cachée) ;
             valeur = distance de la base au point déplacé, projetée sur l'axe référence -> base ;
  angle    : 4 = base, 5 = mobile, 6 = centre (caché), 7 = axe (caché, 3D) ;
             valeur = angle centre->base / centre->point déplacé, autour de l'axe (+512 : sens inverse).
Drapeaux ajoutés : +128 hotspot caché, +256 base elle aussi déplaçable.

Ici, une « prise » est une position où l'objet montre au moins une poignée mobile ; elle porte
une ou plusieurs poignées (un coin de table règle à la fois A et B). Positions en mètres,
dans le repère local de l'objet.
"""
from __future__ import division, print_function, absolute_import
import math

LONGUEUR, ANGLE = "longueur", "angle"
# paramètres qui ne doivent pas devenir négatifs ou nuls en tirant trop loin
DIMENSIONS = ("a", "b", "zzyzx")
MINI = 0.001


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-12 else None


def _plus_proche(hs, i, param, plan, types):
    """Hotspot de même paramètre et de type voulu le plus proche de l'indice i : d'abord parmi ceux
    qui le précèdent (les scripts écrivent base, référence puis mobile), sinon parmi les suivants."""
    def ok(h):
        return h["param"] == param and h["plan"] == plan and (h["flags"] & 127) in types
    for j in range(i - 1, -1, -1):
        if ok(hs[j]):
            return hs[j]
    for j in range(i + 1, len(hs)):
        if ok(hs[j]):
            return hs[j]
    return None


def poignees(hotspots):
    """Liste des poignées : {param, kind, mobile, base, dir} (longueur) ou {…, centre, axe, sens} (angle)."""
    out = []
    for i, h in enumerate(hotspots):
        f = h["flags"] & 127
        if not h["param"] or f not in (2, 5) or h["flags"] & 128 or "index" in h:
            continue
        p = h["param"]
        if f == 2:
            base = _plus_proche(hotspots, i, p, h["plan"], (1,))
            ref = _plus_proche(hotspots, i, p, h["plan"], (3,))
            if base is None or ref is None:
                continue
            d = _unit(_sub(base["pos"], ref["pos"]))
            if d is None:
                continue
            out.append({"param": p, "kind": LONGUEUR, "mobile": h["pos"], "base": base["pos"], "dir": d})
        else:
            base = _plus_proche(hotspots, i, p, h["plan"], (4,))
            centre = _plus_proche(hotspots, i, p, h["plan"], (6,))
            if base is None or centre is None:
                continue
            axe = _plus_proche(hotspots, i, p, h["plan"], (7,)) if not h["plan"] else None
            n = _unit(_sub(axe["pos"], centre["pos"])) if axe else _unit(h.get("axez", (0, 0, 1)))
            sens = -1.0 if h["flags"] & 512 else 1.0
            out.append({"param": p, "kind": ANGLE, "mobile": h["pos"], "base": base["pos"],
                        "centre": centre["pos"], "axe": n or (0.0, 0.0, 1.0), "sens": sens})
    return out


def _cle(p):
    return tuple(int(round(c * 1e5)) for c in p)


def prises(hotspots):
    """[(position, [poignées])] : une prise par position, sans doublon (3D et 2D se recouvrent)."""
    ordre, par_pos = [], {}
    for pg in poignees(hotspots):
        k = _cle(pg["mobile"])
        if k not in par_pos:
            par_pos[k] = []
            ordre.append(k)
        if all(q["param"] != pg["param"] for q in par_pos[k]):
            par_pos[k].append(pg)
    return [(par_pos[k][0]["mobile"], par_pos[k]) for k in ordre]


TOL_LONGUEUR = 0.001  # m
TOL_ANGLE = 0.5  # degrés


def verifier(liste_prises, values):
    """Écarte les poignées qui ne disent pas la valeur actuelle de leur paramètre.

    Une poignée juste, lue à sa propre position, rend la valeur du paramètre (c'est ainsi
    qu'Archicad la place). Sinon le triplet a été mal apparié, ou le script place sa poignée
    autrement : la tirer donnerait un résultat faux. Rend (prises gardées, [(param, raison)]).
    """
    env = dict((k.lower(), v) for k, v in (values or {}).items())
    gardees, ecartees = [], []
    for pos, l in liste_prises:
        bonnes = []
        for pg in l:
            cur = env.get(pg["param"])
            v = valeur(pg, pos)
            if not isinstance(cur, (int, float)) or isinstance(cur, bool):
                ecartees.append((pg["param"], "pas un paramètre numérique de l'objet"))
            elif v is None:
                ecartees.append((pg["param"], "axe indéfini"))
            elif pg["kind"] == ANGLE:
                d = abs((v - float(cur) + 180.0) % 360.0 - 180.0)
                if d > TOL_ANGLE:
                    ecartees.append((pg["param"], "lit %.1f° au lieu de %.1f°" % (v, cur)))
                else:
                    bonnes.append(pg)
            elif abs(v - float(cur)) > TOL_LONGUEUR:
                ecartees.append((pg["param"], "lit %.3f m au lieu de %.3f m" % (v, cur)))
            else:
                bonnes.append(pg)
        if bonnes:
            gardees.append((pos, bonnes))
    return gardees, ecartees


def valeur(pg, pos):
    """Valeur du paramètre quand la poignée pg est amenée en pos (repère local, mètres)."""
    if pg["kind"] == LONGUEUR:
        return _dot(_sub(pos, pg["base"]), pg["dir"])
    n = pg["axe"]
    u = _sub(pg["base"], pg["centre"])
    u = _unit(_sub(u, tuple(n[i] * _dot(u, n) for i in range(3))))
    w = _sub(pos, pg["centre"])
    if u is None:
        return None
    v = _cross(n, u)
    a = math.degrees(math.atan2(_dot(w, v), _dot(w, u))) * pg["sens"]
    return a % 360.0


def nouvelles_valeurs(liste_prises, deplacements, values):
    """deplacements : {indice de prise: nouvelle position}. Rend {param: valeur} des paramètres changés."""
    noms = dict((k.lower(), k) for k in values)
    out = {}
    for i, pos in deplacements.items():
        if not 0 <= i < len(liste_prises):
            continue
        avant = liste_prises[i][0]
        for pg in liste_prises[i][1]:
            ancien, nouveau = valeur(pg, avant), valeur(pg, pos)
            if nouveau is None or ancien is None or abs(nouveau - ancien) < 1e-7:
                continue  # le glissement ne touche pas cet axe (ex. coin tiré à l'horizontale : ZZYZX garde sa valeur)
            if pg["param"] in DIMENSIONS:
                nouveau = max(nouveau, MINI)
            out[noms.get(pg["param"], pg["param"])] = nouveau
    return out


def serialiser(liste_prises):
    """Positions des prises pour le plugin : « x,y,z;x,y,z;… » (mètres, repère local)."""
    return ";".join("%.6f,%.6f,%.6f" % tuple(p) for p, _l in liste_prises)


def _hotspot(pos, param, flags):
    return {"pos": pos, "id": None, "param": param, "flags": flags, "display": None,
            "plan": False, "src": "hauteur", "axez": (0.0, 0.0, 1.0)}


def hauteur_par_defaut(hs, shapes, values):
    """Archicad étire la hauteur des objets en 3D même sans poignée déclarée (boîte englobante) :
    si ZZYZX n'a aucune poignée, on en ajoute une au centre du dessus de l'objet."""
    z = values.get("zzyzx", values.get("ZZYZX"))
    if not isinstance(z, (int, float)) or z <= 0 or any(h["param"] == "zzyzx" for h in hs):
        return []
    from .scene import bbox_of
    bb = bbox_of(shapes)
    if bb is None:
        return []
    cx, cy = (bb[0][0] + bb[1][0]) / 2.0, (bb[0][1] + bb[1][1]) / 2.0
    return [_hotspot((cx, cy, 0.0), "zzyzx", 1), _hotspot((cx, cy, -0.001), "zzyzx", 3),
            _hotspot((cx, cy, float(z)), "zzyzx", 2)]


def hotspots_objet(interp_cls, lib, part, values, scene3d=None):
    """HOTSPOT du script 3D, HOTSPOT2 du script 2D, et la poignée de hauteur par défaut."""
    sc = scene3d if scene3d is not None else interp_cls(lib).run_part(part, overrides=values)
    hs = list(sc.hotspots)
    try:
        hs += interp_cls(lib).run_2d(part, overrides=values).hotspots
    except Exception:
        pass
    env = dict((k.lower(), v) for k, v in part.params.defaults.items())
    env.update(dict((k.lower(), v) for k, v in (values or {}).items()))
    return hs + hauteur_par_defaut(hs, sc.shapes, env)
