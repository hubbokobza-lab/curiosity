# -*- coding: utf-8 -*-
"""Ferronnerie d'un garde-corps : ses réglages, ses vides mesurés, son dessin dans la fenêtre. Sans Rhino.

Le motif est calculé par ferronnerie_plan.py et posé par gdl_ferronnerie.py ; le garde-corps (gdl_garde_corps.py) le prend comme un panneau.
Les limites de vides viennent de garde_corps_normes.py : aucune valeur réglementaire n'est écrite ici."""
from __future__ import division, print_function, absolute_import
import json
import garde_corps_normes as GN
import ferronnerie_plan as F

LIBRE = "libre"                      # « Mes courbes »
NOMS = [(m[0], m[1]) for m in F.MODELES] + [(LIBRE, u"Mes courbes")]
RIEN = "aucune"                      # bande retirée : une liste de choix n'a pas de valeur vide ici
FRISES = [(RIEN, u"Sans")] + [(m, F.MOTIFS[m][0]) for m in F.FRISES if m]
MILIEUX = [(m, F.MOTIFS[m][0]) for m in F.BARREAUDAGES]
SECTIONS = F.SECTIONS
RYTHMES = F.RYTHMES
CHAMPS = ("fer_modele", "fer_rythme", "fer_pas", "fer_miroir", "fer_milieu", "fer_haut", "fer_h_haut", "fer_bas", "fer_h_bas", "fer_f", "fer_w", "fer_teinte")
JEU = 5e-4                           # le vide visé reste à un demi-millimètre sous la limite


def depart(modele):
    """Réglages fer_* d'un modèle."""
    r = F.reglages("simple" if modele == LIBRE else modele)
    return {"fer_modele": modele, "fer_rythme": "repete", "fer_pas": r["pas"], "fer_miroir": 1, "fer_milieu": r["milieu"], "fer_haut": r["haut"] or RIEN,
            "fer_h_haut": r["h_haut"], "fer_bas": r["bas"] or RIEN, "fer_h_bas": r["h_bas"], "fer_f": r["f"], "fer_w": r["w"], "fer_teinte": "noir"}


def reglages(v, hauteur, rives=0):
    """Réglages du garde-corps -> réglages de ferronnerie_plan pour une travée de cette hauteur."""
    d = depart(v.get("fer_modele") or "simple")
    q = lambda n: v[n] if v.get(n) not in (None, "") else d[n]
    b = lambda n: "" if q(n) == RIEN else q(n)
    w = float(q("fer_w"))
    libre = v.get("fer_courbes") if q("fer_modele") == LIBRE else None
    return F.reglages("simple", hauteur=round(hauteur, 4), haut=b("fer_haut"), h_haut=float(q("fer_h_haut")), milieu=q("fer_milieu"), bas=b("fer_bas"),
                      h_bas=float(q("fer_h_bas")), pas=max(0.03, float(q("fer_pas"))), f=q("fer_f"), w=w, e=w if q("fer_f") != "plat" else 0.4 * w,
                      miroir=int(bool(v.get("fer_miroir", 1))), rythme=q("fer_rythme"), courbes=libre or None, rives=rives,
                      pas_droits=min(0.115, GN.SPHERE - 2 * JEU + w))


def pas_libre(courbes, v, hauteur):
    """Pas qui garde les proportions des courbes de l'utilisateur."""
    r = reglages(dict(v, fer_courbes=courbes), hauteur)
    H = [b[3] for b in F.bandes(r)[0] if b[0] == "milieu"][0]
    return max(0.03, round(courbes["l"] * H / courbes["h"], 3))


_MEMO = {}


def _travees(r, longueurs):
    """Les travées qui peuvent être les pires : celle où chaque bande a son module le plus large, et la plus courte."""
    L = sorted(set(round(x, 3) for x in longueurs if x > 0.05))
    out = []
    for i in range(len(F.bandes(r)[0])):
        pire = lambda x: x / max(1, round(x / F.bandes(r)[0][i][4]))
        out.append(max(L, key=pire))
    return sorted(set(out + L[:1]))


def vides(r, longueurs, bas, pentes=(0.0, 0.0)):
    """[(diamètre, hauteur au-dessus du sol, admis)] : les plus grandes sphères qui passent, sous 0,80 m puis au-dessus. bas : dessous du motif."""
    cle = json.dumps([sorted((k, x) for k, x in r.items()), [round(x, 3) for x in longueurs], round(bas, 3), [round(p, 3) for p in pentes]], sort_keys=True)
    if cle in _MEMO:
        return _MEMO[cle]
    if len(_MEMO) > 300:
        _MEMO.clear()
    out = {}
    seuil = min(r["hauteur"], max(0.0, GN.Z_SPHERE + GN.SPHERE / 2.0 - bas))        # centre d'une sphère de 11 cm posée à 0,80 m
    for x in _travees(r, longueurs):
        t = F.travee(r, x)
        for p in sorted(set(round(q, 3) for q in pentes)):
            for lim, z0, z1 in ((GN.SPHERE, 0.0, seuil), (GN.SPHERE_HAUT, seuil, r["hauteur"])):
                if z1 - z0 > 0.01:
                    d, _x, z = F.plus_grand_vide(t, z0, z1, p)
                    if d > out.get(lim, (0.0,))[0]:
                        out[lim] = (d, z + bas, lim)
    _MEMO[cle] = [out[k] for k in sorted(out)]
    return _MEMO[cle]


def mesure(v, hauteur, bas, longueurs, pentes, support=0.0, rives=0):
    """Ce que garde_corps_normes attend d'un motif."""
    r = reglages(v, hauteur, rives)
    t = F.travee(r, max(longueurs))
    grimpe = False
    for f in t.fers:
        for a, b in zip(f["p"], f["p"][1:]):
            z = (a[1] + b[1]) / 2.0 + bas + support
            if not f.get("traverse") and GN.APPUI_BAS <= z < GN.APPUI_HAUT and abs(b[0] - a[0]) > 0.35 * abs(b[1] - a[1]):
                grimpe = True
    trav = [z + r["traverse"] / 2.0 + bas for z in F.bandes(r)[1][:-1]]
    return {"vides": vides(r, longueurs, bas + support, pentes), "grimpe": grimpe, "traverses": trav}


def pas_admis(v, hauteur, bas, longueurs, pentes, support=0.0, rives=0):
    """Le plus grand pas, celui du modèle au plus, dont les vides passent la norme ; à défaut, celui du modèle. Une traverse entre 10 et
    60 cm du sol ferait un appui, donc un garde-corps plus haut : le motif est d'abord resserré jusqu'à ce que le pied n'entre plus."""
    p0 = depart(v.get("fer_modele") or "simple")["fer_pas"]
    if v.get("fer_modele") == LIBRE and v.get("fer_courbes"):
        p0 = pas_libre(v["fer_courbes"], v, hauteur)
    r = reglages(v, hauteur, rives)
    appui = any(GN.APPUI_BAS <= z + r["traverse"] / 2.0 + bas + support < GN.APPUI_HAUT for z in F.bandes(r)[1][1:-1])
    p, admis = p0, None
    for _i in range(9):
        q = vides(reglages(dict(v, fer_pas=p), hauteur, rives), longueurs, bas + support, pentes)
        if all(d < lim - JEU for d, _z, lim in q):
            admis = admis or p
            if not appui or max(d for d, _z, _l in q) < GN.VIDE_PIED - JEU:
                return p
        p = round(p - max(0.004, 0.05 * p0), 4)
        if p < 0.05:
            break
    return admis or p0


def sans_effet(v, pose):
    """Réglages du motif sans effet ; pose : la ferronnerie est l'élément posé."""
    if not pose:
        return set(CHAMPS + ("fer_autres", "fer_aide"))
    libre, s = v.get("fer_modele") == LIBRE, set()
    if libre:
        s.add("fer_milieu")
    else:
        s.update(("fer_autres", "fer_aide"))
        if v.get("fer_milieu") in F.DROITS:
            s.add("fer_rythme")
    if not (libre or "volutes_s" in (v.get("fer_milieu"), v.get("fer_haut"), v.get("fer_bas"))):
        s.add("fer_miroir")
    for n in ("haut", "bas"):
        if v.get("fer_" + n) in (RIEN, "", None):
            s.add("fer_h_" + n)
    return s


def schema(v, W, Ht, hauteur, longueur, lettres):
    """Une travée de face, à l'échelle, avec ses cotes."""
    r = reglages(v, hauteur)
    t = F.travee(r, longueur)
    k = min((W - 96.0) / longueur, (Ht - 40.0) / hauteur)
    x0, y0 = 58.0 + (W - 96.0 - k * longueur) / 2.0, Ht - 12.0
    X, Y = lambda x: x0 + k * x, lambda z: y0 - k * z
    out = [("f", [(X(a) - 2, Y(0)), (X(a) + 2, Y(0)), (X(a) + 2, Y(hauteur)), (X(a) - 2, Y(hauteur))], "metal", None) for a in (0.0, longueur)]
    for f in t.fers:
        p = f["p"] + ([f["p"][0]] if f.get("ferme") else [])
        pas = max(1, len(p) // 26)
        p = [q for i, q in enumerate(p) if i % pas == 0 or i == len(p) - 1]
        out.append(("l", [(X(a), Y(b)) for a, b in p], "metal", None))
    n, L = t.modules["milieu"]
    a = X((longueur - n * L) / 2.0) if r["rythme"] == "centre" else X(0)
    out.append(("c", "fer_pas", lettres["fer_pas"], a, Y(hauteur) - 14, a + k * L, Y(hauteur) - 14, 0))
    ban = dict((b[0], b) for b in F.bandes(r)[0])
    for n in ("haut", "bas"):
        if n in ban:
            z, h = ban[n][2:4]
            out.append(("c", "fer_h_" + n, lettres["fer_h_" + n], X(0) - 16, Y(z + h), X(0) - 16, Y(z), 0))
    return out
