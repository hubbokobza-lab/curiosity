# -*- coding: utf-8 -*-
"""Végétation : arbres, arbustes et touffes posés sur la géométrie existante.

    un point             ->  un sujet
    une courbe           ->  un alignement (écart réglable)
    une courbe fermée    ->  un massif à l'intérieur (ou un alignement sur le contour, au choix)
    une surface, un maillage, une polysurface  ->  un massif qui suit le relief
    une face d'un volume  ->  un massif sur cette face seule (on la clique)

Dans un massif, rien ne dépasse de l'emprise : une touffe reste à son rayon du bord (le rayon mesuré
sur ses blocs), un arbre ou un arbuste y a son pied, sa couronne pouvant la déborder.

Poids : chaque essence est générée en quelques variantes (4 par défaut), chacune un bloc de un à
trois maillages (bois, feuilles, fleurs). Chaque sujet est une instance d'une variante tirée au
hasard, tournée et mise à sa taille : cent arbres pèsent quatre arbres. Trois niveaux de détail,
avec un plafond de faces par plante (gdl_vegetation_formes.PLAFONDS).

La plantation entière est UN objet Curiosity (un bloc de blocs) : la commande Curiosity, objet
sélectionné, rouvre ses réglages. Elle suit ses points, courbes et surfaces d'origine (gdl_suivi) :
un point tiré, un contour déplacé, et elle se refait. Les plantes encore dans le contour restent où
elles sont (gdl_constance) ; seuls les vides sont complétés.

Les formes (Weber et Penn pour les arbres, couches de brins pour les touffes) sont dans
gdl_vegetation_formes ; le semis et l'alignement dans gdl_vegetation_pose. Pour l'outil commun de
disposition : especes(), sources(), encombrement() (voir docs/generateur-vegetation.md).
"""
from __future__ import division, print_function, absolute_import
import sys, math, json, time, random, hashlib
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_constance as C
import gdl_core as core
from gdl_core import P
import gdl_modulation as M
import gdl_lien
import gdl_plan
import gdl_suivi
import gdl_vegetation_formes as V
import gdl_vegetation_pose as S

ID = "VEGETATION"
PREFIX = ID + ":"
CATEGORIE = "Végétation"
PREFIXE_DEF = "Curiosity végétation "     # blocs des variantes
SUPPORT = "Curiosity Support"             # texte utilisateur : identifiants des objets d'origine
ROLE = "plante"                           # rôle des sujets dans la modulation
PROVENANCE = "Curiosity"
VERSION = "veg3+" + V.VERSION            # veg3 : matériaux de rendu
MAX_SUJETS = 20000

# Ce que la modulation peut faire varier, avec les bornes et le pas par défaut du générateur.
# hauteur : bornes en proportion de la hauteur réglée ; courbure : valeurs rangées par pas, parce
# que chaque valeur demande ses propres blocs (0,5 : cinq jeux de variantes au plus).
BORNES = {"hauteur": (0.3, 2.5, 0.0), "densite": (0.0, 3.0, 0.0), "courbure": (0.0, 2.0, 0.5),
          "echelle": (0.2, 3.0, 0.0)}   # garde-fous, quoi que l'utilisateur règle dans le branchement
NIVEAUX = [d for d, _l in V.DETAILS]   # niveau de détail modulé : 1 silhouette, 2 intermédiaire, 3 complet
STATS = {}   # nom de bloc -> (faces, secondes) des variantes générées dans cette session
RAYONS = {}  # nom de bloc -> rayon réel de la variante, en mètres (le plus loin de son pied, vu de dessus)


# ----------------------------------------------------------------------------
# Essences : interface pour les autres générateurs (dispositions)
# ----------------------------------------------------------------------------
def especes(genre=None):
    """[(clé, nom)] ; genre : "arbre", "arbuste", "touffe" ou None (tout)."""
    return V.especes(genre)


def encombrement(cle):
    """(diamètre, hauteur) en mètres de l'essence type : pour une distance minimale."""
    e = V.ESPECES[cle]
    return e["envergure"], e["hauteur"]


def _signature(graine, courbure, feuillage, saison):
    txt = "%s|%d|%.3f|%.3f|%s" % (VERSION, int(graine), courbure, feuillage, saison)
    return hashlib.md5(txt.encode("utf-8")).hexdigest()[:6]


# IronPython (Rhino 7) convertit les tableaux si lentement que le remplissage sommet par sommet y va deux fois plus vite
_RAPIDE = [sys.platform != "cli"]   # passe à False si le remplissage en bloc échoue une fois (autre version de Rhino)


def _mesh_en_bloc(sommets, faces, k):
    """Maillage rempli en deux appels (tableaux copiés d'un bloc) au lieu d'un appel par sommet et
    par face : neuf fois plus rapide en Python 3 (Rhino 8 et 9), où chaque appel à Rhino coûte cher."""
    import clr
    import System
    from System.Runtime.InteropServices import GCHandle, GCHandleType, Marshal
    plat = []
    for p in sommets:
        plat.append(p[0] * k)
        plat.append(p[1] * k)
        plat.append(p[2] * k)
    idx = []
    for f in faces:
        idx.append(f[0])
        idx.append(f[1])
        idx.append(f[2])
        idx.append(f[3] if len(f) == 4 else f[2])
    me = rg.Mesh()
    for source, typ, n, par in ((System.Array[System.Double](plat), rg.Point3d, len(sommets), 3),
                                (System.Array[System.Int32](idx), rg.MeshFace, len(faces), 4)):
        cible = System.Array.CreateInstance(clr.GetClrType(typ), n)
        prise = GCHandle.Alloc(cible, GCHandleType.Pinned)
        try:
            Marshal.Copy(source, 0, prise.AddrOfPinnedObject(), par * n)
        finally:
            prise.Free()
        if par == 3:
            me.Vertices.AddVertices(cible)
        else:
            me.Faces.AddFaces(cible)
    if me.Vertices.Count != len(sommets) or me.Faces.Count != len(faces):
        raise ValueError("maillage incomplet")
    me.Normals.ComputeNormals()
    me.Compact()
    return me


def _mesh(sommets, faces, k):
    if _RAPIDE[0] and len(faces) > 50:
        try:
            return _mesh_en_bloc(sommets, faces, k)
        except Exception as ex:
            _RAPIDE[0] = False
            print("Végétation : maillage en bloc indisponible (%s) ; remplissage sommet par sommet." % ex)
    me = rg.Mesh()
    for p in sommets:
        me.Vertices.Add(p[0] * k, p[1] * k, p[2] * k)
    for f in faces:
        if len(f) == 3:
            me.Faces.AddFace(f[0], f[1], f[2])
        else:
            me.Faces.AddFace(f[0], f[1], f[2], f[3])
    me.Normals.ComputeNormals()
    me.Compact()
    return me


def habiller(doc, attributs, rgb):
    """Couleur d'objet, et matériau mat de la même couleur (créé au besoin) : en mode Rendu, la couleur d'objet
    ne se voit pas. Sert aussi au semis de plantes (gdl_disposer)."""
    rgb = tuple(int(q) for q in rgb[:3])
    attributs.ObjectColor = Color.FromArgb(*rgb)
    attributs.ColorSource = rdo.ObjectColorSource.ColorFromObject
    nom = "Curiosity - végétation %d-%d-%d" % rgb
    i = next((m.Index for m in doc.Materials if not m.IsDeleted and m.Name == nom), -1)
    if i < 0:
        m = rdo.Material()
        m.Name = nom
        m.DiffuseColor = Color.FromArgb(*rgb)
        m.ToPhysicallyBased()
        p = m.PhysicallyBased
        p.BaseColor = Rhino.Display.Color4f(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, 1.0)
        p.Metallic, p.Roughness, p.Opacity = 0.0, 0.9, 1.0
        i = doc.Materials.Add(m)
    if i >= 0:
        attributs.MaterialIndex = i
        attributs.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
    return attributs


def variantes(doc, cle, detail="intermediaire", nombre=4, graine=1, courbure=1.0, feuillage=1.0, saison="ete"):
    """Blocs des variantes d'une essence (créés au besoin), pied à l'origine, à l'échelle du modèle."""
    e = V.ESPECES[cle]
    k = core.unit_factor(doc)
    sig = _signature(graine, courbure, feuillage, saison)
    out = []
    for i in range(max(1, int(nombre))):
        nom = "%s%s %s %d %s" % (PREFIXE_DEF, cle, detail, i + 1, sig)
        d = doc.InstanceDefinitions.Find(nom)
        if d is not None and not d.IsDeleted:
            out.append(d)
            continue
        t0 = time.time()
        m = V.generer(cle, detail, graine, i, courbure, feuillage, saison)
        geoms, attrs = [], []
        for matiere in m.ordre:
            sommets, faces = m.parts[matiere]
            geoms.append(_mesh(sommets, faces, k))
            a = rdo.ObjectAttributes()
            a.Name = matiere
            habiller(doc, a, m.couleurs.get(matiere, (120, 140, 90)))
            attrs.append(a)
        desc = "%s (%s), %s, variante %d : %d faces" % (e["nom"], e["latin"], detail, i + 1, m.nb_faces())
        idx = doc.InstanceDefinitions.Add(nom, desc, rg.Point3d.Origin, geoms, attrs)
        if idx < 0:
            continue
        STATS[nom] = (m.nb_faces(), time.time() - t0)
        m.mesurer()
        RAYONS[nom] = m.rayon
        out.append(doc.InstanceDefinitions[idx])
    return out


def sources(doc, cle, detail="intermediaire", nombre=4, graine=1, courbure=1.0, feuillage=1.0, saison="ete"):
    """Sources au format de gdl_repartition (« bloc:<nom> ») des variantes d'une essence : ce que
    l'outil de semis de la branche dispositions peut poser tel quel."""
    return ["bloc:" + d.Name for d in variantes(doc, cle, detail, nombre, graine, courbure, feuillage, saison)]


def rayon_bloc(d, k):
    """Rayon réel d'une variante (mètres) : son sommet le plus loin du pied, vu de dessus. L'envergure
    déclarée de l'essence est un ordre de grandeur ; des brins retombants la dépassent."""
    if d.Name not in RAYONS:
        r = 0.0
        for o in d.GetObjects():
            g = o.Geometry
            if isinstance(g, rg.Mesh):
                for q in g.Vertices:
                    c = q.X * q.X + q.Y * q.Y
                    if c > r:
                        r = c
        RAYONS[d.Name] = math.sqrt(r) / k
    return RAYONS[d.Name]


def purger(doc):
    """Retire les blocs de variantes qui ne servent plus (après un changement de réglages)."""
    n = 0
    for d in list(doc.InstanceDefinitions):
        if d is None or d.IsDeleted or not d.Name.startswith(PREFIXE_DEF):
            continue
        n += core.effacer_bloc(doc, d)
    return n


# ----------------------------------------------------------------------------
# Fenêtre d'options
# ----------------------------------------------------------------------------
def _defauts_disposition(cle):
    e = V.ESPECES[cle]
    env = e["envergure"]
    if e["genre"] == "touffe":
        return {"entraxe": round(env * 0.8, 2), "densite": round(min(1500.0, 160.0 / (env * env)), 0),
                "distance": round(env * 0.45, 2)}
    # densité en sujets pour 100 m² : un arbre pour 100 m² se lit mieux que 0,01 par m²
    return {"entraxe": round(env * 0.8, 1), "densite": round(90.0 / (env * env), 2), "distance": round(env * 0.6, 1)}


def _tabs(cle):
    e = V.ESPECES[cle]
    d = _defauts_disposition(cle)
    toutes = [("", "Aucune")] + V.especes()
    return [
        ("Plante", [
            P("espece", "Essence", "choice", cle, options=V.especes(e["genre"])),
            P("detail", "Niveau de détail", "choice", "intermediaire", options=list(V.DETAILS)),
            P("hauteur", "Hauteur", "length", e["hauteur"], 0.02, 60.0),
            P("taille_v", "Variation de taille d'un sujet à l'autre (± %)", "int", 15, 0, 60),
            P("variantes", "Variantes tirées au hasard", "int", 4, 1, 8),
            P("graine", "Graine (tirage n°)", "int", 1, 0, 99999),
            P("saison", "Saison", "choice", "ete", options=list(V.SAISONS)),
            core.avance(P("courbure", "Courbure des branches, retombée des brins (1 : essence type)",
                          "real", 1.0, 0.0, 2.0)),
            core.avance(P("feuillage", "Densité du feuillage (1 : essence type)", "real", 1.0, 0.3, 2.0)),
        ]),
        ("Disposition", [
            P("ferme", "Courbe fermée", "choice", "massif",
              options=[("massif", "Remplir l'intérieur"), ("alignement", "Planter le long du contour")]),
            P("entraxe", "Sur une courbe : écart entre les sujets", "length", d["entraxe"], 0.05, 200.0),
            P("densite", "Dans un massif : sujets pour 100 m²", "real", d["densite"], 0.0, 5000.0),
            P("distance", "Dans un massif : distance minimale entre sujets", "length", d["distance"], 0.0, 100.0),
            P("rotation", "Tourner chaque sujet au hasard", "bool", 1),
            core.avance(P("marge", "Massif : retrait depuis le bord", "length", 0.0, 0.0, 50.0)),
        ]),
        ("Mélange", [
            P("espece_b", "Deuxième essence", "choice", "", options=toutes),
            P("part_b", "Part de la deuxième essence (%)", "int", 30, 0, 100),
            P("espece_c", "Troisième essence", "choice", "", options=toutes),
            P("part_c", "Part de la troisième essence (%)", "int", 20, 0, 100),
        ]),
    ]


def _f(values, nom, defaut):
    try:
        v = values.get(nom)
        return float(v) if v is not None else defaut
    except (TypeError, ValueError):
        return defaut


def _contraindre(values, changed=""):
    v = dict(values)
    cle = v.get("espece")
    if cle not in V.ESPECES:
        return v
    if changed == "espece":   # autre essence : sa hauteur et sa disposition types
        v["hauteur"] = V.ESPECES[cle]["hauteur"]
        v.update(_defauts_disposition(cle))
    v["courbure"] = max(0.0, min(2.0, _f(v, "courbure", 1.0)))
    v["feuillage"] = max(0.3, min(2.0, _f(v, "feuillage", 1.0)))
    v["densite"] = max(0.0, min(5000.0, _f(v, "densite", 1.0)))
    if v.get("part_b", 0) + v.get("part_c", 0) > 100:
        v["part_c"] = max(0, 100 - int(v.get("part_b", 0)))
    mod = v.get("modulation")
    if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
            and not mod.get("liens"):   # onglet laissé tel quel : mêmes valeurs (et même bloc) que sans lui
        v.pop("modulation")
    return v


def cibles(values):
    """Ce que l'onglet Modulation fait varier d'un sujet à l'autre (docs/modulation-interface.md) :
    bornes et pas proposés autour des valeurs réglées, que l'utilisateur change dans le branchement."""
    h = _f(values, "hauteur", 1.0)
    n = len(_melange_de(values)) if values.get("espece") in V.ESPECES else 1
    r = [M.cible("hauteur", "Hauteur", round(0.6 * h, 3), round(1.4 * h, 3), 0.0, unite="m"),
         M.cible("densite", "Densité (facteur, 1 : réglage)", 0.2, 2.0, 0.05),
         M.cible("echelle", "Échelle", 0.7, 1.3, 0.05),
         M.cible("rotation", "Rotation", -180.0, 180.0, 15.0, unite="°"),
         # chaque valeur de courbure et chaque niveau demandent leurs blocs : valeurs rangées par pas
         M.cible("courbure", "Courbure (facteur, 1 : essence type)", 0.5, 1.5, 0.5),
         M.cible("detail", "Niveau de détail (1 silhouette, 2 intermédiaire, 3 complet)", 1, 3, entier=True)]
    if n > 1:
        r.append(M.cible("essence", "Essence du mélange (1 : la première)", 1, n, entier=True))
    return [(ROLE, "Sujets plantés", r)]


def bornes(values):
    """{paramètre: (minimum, maximum, pas)} par défaut des réglages modulables, dans leur unité."""
    h = _f(values, "hauteur", 1.0)
    out = dict(BORNES)
    out["hauteur"] = (round(BORNES["hauteur"][0] * h, 3), round(BORNES["hauteur"][1] * h, 3), 0.0)
    return out


_APERCU = {}


def apercu(values):
    """Aperçu de la fenêtre : un sujet de l'essence principale (une variante, détail allégé)."""
    cle = values.get("espece")
    if cle not in V.ESPECES:
        return []
    detail = "silhouette" if values.get("detail") == "silhouette" else "intermediaire"
    cle_cache = (cle, detail, values.get("graine"), round(_f(values, "courbure", 1.0), 2),
                 round(_f(values, "feuillage", 1.0), 2), values.get("saison"), round(_f(values, "hauteur", 1.0), 3))
    if cle_cache not in _APERCU:
        _APERCU.clear()
        m = V.generer(cle, detail, int(values.get("graine") or 0), 0, _f(values, "courbure", 1.0),
                      _f(values, "feuillage", 1.0), values.get("saison") or "ete")
        f = _f(values, "hauteur", V.ESPECES[cle]["hauteur"]) / V.ESPECES[cle]["hauteur"]
        _APERCU[cle_cache] = [(_mesh(m.parts[n][0], m.parts[n][1], f), m.couleurs.get(n, (120, 140, 90)), "mesh")
                              for n in m.ordre]
    return _APERCU[cle_cache]


_PLAN = {}
TROP_PLAN = 2500


def plan(values):
    """Plan de la plantation pour la fenêtre d'options : les mêmes places, essences et tailles que planter(), sans faire les
    plantes. Une touffe est tenue à l'envergure de son essence type, planter() au rayon réel de chaque variante. None au-delà
    de TROP_PLAN sujets : le semis prendrait plus d'une demi-seconde à chaque réglage."""
    cle = json.dumps([values.get(n) for n in ("supports", "depart", "entraxe", "densite", "distance", "marge", "ferme", "graine", "taille_v",
                                              "rotation", "hauteur", "espece", "espece_b", "part_b", "espece_c", "part_c")])
    if cle in _PLAN:
        return _PLAN[cle]
    _PLAN.clear()
    r = None
    aire = 0.0
    for s in values.get("supports") or []:
        q = [(p[0], p[1]) for p in (s.get("bords") or [[]])[0]] if s["type"] == "surface" else (s["pts"] if s.get("ferme") else [])
        aire += abs(gdl_plan.E.aire([(p[0], p[1]) for p in q])) if len(q) > 2 else 0.0
    if values.get("supports") and values.get("espece") in V.ESPECES and aire * _f(values, "densite", 1.0) / 100.0 <= TROP_PLAN:
        melange = _melange_de(values)
        parts = [p for _c, p in melange]
        type_ = V.ESPECES[melange[0][0]]["hauteur"]
        rapport = _f(values, "hauteur", type_) / type_
        demi = [encombrement(c)[0] / 2.0 * rapport for c, _p in melange]
        touffe = [V.ESPECES[c]["genre"] == "touffe" for c, _p in melange]
        tv = max(0.0, min(0.9, _f(values, "taille_v", 0.0) / 100.0))
        sujets = []
        for rnd, x, y, _z, _u, _v, tp, bord, _angle in _semes(values, [d if t else 0.0 for d, t in zip(demi, touffe)], parts):
            i = tp if tp is not None else S.choisir(parts, rnd)      # tirages dans l'ordre de planter()
            d = demi[i] * (1.0 + tv * (2 * rnd.random() - 1))
            if values.get("rotation", 1):
                rnd.random()
            rnd.random()
            sujets.append((x, y, min(d, bord) if bord is not None and touffe[i] else d, i))
        r = gdl_plan.plan_vegetation(values, sujets)
    _PLAN[cle] = r
    return r


def spec(cle="chene"):
    if cle not in V.ESPECES:
        return None
    e = V.ESPECES[cle]
    genre = dict(V.GENRES)[e["genre"]]
    return {
        "id": ID, "name": genre, "dialog_title": "Options : végétation (%s)" % genre.lower(),
        "general": [], "tabs": _tabs(cle), "constrain": _contraindre, "build": apercu,
        "creer": creer, "modulation": cibles, "modulation_bornes": bornes, "version": VERSION,
        "habillage": lambda s: gdl_plan.habillage_vegetation(plan),
        "texte_utilisateur": lambda values: {"Essence": _noms(values)},
        "meta": {"source": "Généré par Curiosity (arbres : méthode de Weber et Penn, 1995)",
                 "licence": "Curiosity"},
    }


def _melange_de(values):
    """[(clé, part)] des essences plantées."""
    b, c = values.get("espece_b") or "", values.get("espece_c") or ""
    pb = int(values.get("part_b") or 0) if b in V.ESPECES else 0
    pc = int(values.get("part_c") or 0) if c in V.ESPECES else 0
    out = [(values.get("espece"), max(0, 100 - pb - pc))]
    if pb:
        out.append((b, pb))
    if pc:
        out.append((c, pc))
    return out


def _noms(values):
    return ", ".join("%s %d %%" % (V.ESPECES[c]["nom"], p) if len(_melange_de(values)) > 1
                     else V.ESPECES[c]["nom"] for c, p in _melange_de(values))


def familles():
    """Entrées du sélecteur : Végétation > Arbres, Arbustes, Buissons, Vivaces, Graminées, Herbe ;
    une variante par essence."""
    fam = {}
    for f_, lab in V.FAMILLES:
        fam[lab] = [(nom, PREFIX + cle, None, "Essentiel", PROVENANCE) for cle, nom in V.de_famille(f_)]
    return {CATEGORIE: fam}


# ----------------------------------------------------------------------------
# Éléments pour la disposition dans une emprise (docs/disposition-interface.md)
# ----------------------------------------------------------------------------
def disposable(dims, reglages):
    """Un sujet de l'essence reglages["espece"], à la hauteur de la place (dims["ZZYZX"], mètres),
    pied à l'origine : [(maillage, couleur, "solid")], un maillage par matière (bois, feuillage…)."""
    cle = reglages.get("espece")
    e = V.ESPECES[cle]
    h = float(dims.get("ZZYZX") or 0.0) or e["hauteur"]
    m = V.generer(cle, reglages.get("detail") or "intermediaire", int(reglages.get("graine") or 1),
                  int(reglages.get("variante") or 0))
    f = h / e["hauteur"]
    return [(_mesh(m.parts[n][0], m.parts[n][1], f), m.couleurs.get(n, (120, 140, 90)), "solid")
            for n in m.ordre]


def _boite(dims, reglages):
    """Boîte réelle (envergure, envergure, hauteur) du sujet à la hauteur de la place."""
    e = V.ESPECES[reglages.get("espece")]
    h = float(dims.get("ZZYZX") or 0.0) or e["hauteur"]
    env = e["envergure"] * h / e["hauteur"]
    return (env, env, h)


def _disposables():
    lab = dict(V.FAMILLES)
    out = []
    for cle in V.ORDRE:
        e = V.ESPECES[cle]
        out.append({"nom": e["nom"], "objet": disposable,
                    "tailles": [(e["envergure"], e["envergure"], e["hauteur"])],
                    "reglages": {"espece": cle, "detail": "intermediaire"},
                    "encombrement": _boite,
                    "libelle": "%s (%s)" % (e["nom"], lab[V.famille(cle)].lower())})
    return out


DISPOSABLES = _disposables()


# ----------------------------------------------------------------------------
# Supports : la géométrie existante, relevée en mètres
# ----------------------------------------------------------------------------
def _grille(mesh, k, n=56):
    """Relief d'une surface vue de dessus : grille d'altitudes (None hors de la surface)."""
    bb = mesh.GetBoundingBox(True)
    lx, ly = bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y
    if lx < 1e-9 or ly < 1e-9:
        return None
    nx = max(3, min(n, int(round(n * lx / max(lx, ly))) + 1))
    ny = max(3, min(n, int(round(n * ly / max(lx, ly))) + 1))
    dx, dy = lx / (nx - 1), ly / (ny - 1)
    haut = bb.Max.Z + max(lx, ly)
    z, touche = [], 0
    bas = rg.Vector3d(0, 0, -1)
    for j in range(ny):
        for i in range(nx):
            # un rien à l'intérieur sur les bords, pour que le bord de la surface soit relevé
            x = bb.Min.X + dx * min(max(i, 0.002), nx - 1.002)
            y = bb.Min.Y + dy * min(max(j, 0.002), ny - 1.002)
            t = rg.Intersect.Intersection.MeshRay(mesh, rg.Ray3d(rg.Point3d(x, y, haut), bas))
            if t >= 0:
                z.append(round((haut - t) / k, 4))
                touche += 1
            else:
                z.append(None)
    if touche < 4:
        return None
    return {"x0": bb.Min.X / k, "y0": bb.Min.Y / k, "dx": dx / k, "dy": dy / k, "nx": nx, "ny": ny, "z": z}


def _mesh_de(geo):
    if isinstance(geo, rg.Mesh):
        return geo
    if isinstance(geo, rg.Extrusion):
        geo = geo.ToBrep()
    elif isinstance(geo, rg.Surface):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Brep):
        parts = rg.Mesh.CreateFromBrep(geo, rg.MeshingParameters.FastRenderMesh)
        if parts:
            m = rg.Mesh()
            for p in parts:
                m.Append(p)
            return m
    return None


def _texte(x):
    return type(x).__name__ in ("str", "unicode")


def lien(x):
    """Support désigné -> (identifiant ou objet, face ou None). Accepte un identifiant, un objet,
    (identifiant, face) ou le texte mémorisé « id|face » (le format de gdl_disposer.ecrire_lien)."""
    if isinstance(x, (tuple, list)) and len(x) == 2:
        return x[0], (None if x[1] is None else int(x[1]))
    if _texte(x):
        a, f = x.strip(), None
        if "|" in a:
            a, b = a.split("|", 1)
            try:
                f = int(b)
            except ValueError:
                f = None
        return rs.coerceguid(a.strip()), f
    return x, None


def ecrire_lien(x):
    oid, face = lien(x)
    oid = oid.Id if isinstance(oid, rdo.RhinoObject) else oid
    return "%s|%d" % (oid, face) if face is not None else str(oid)


def _boucle(pts, k):
    """Contour fermé vu de dessus, en mètres, 600 sommets au plus ; None s'il est dégénéré."""
    out = []
    for q in pts:
        c = [round(q.X / k, 4), round(q.Y / k, 4)]
        if not out or c != out[-1]:
            out.append(c)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    if len(out) > 600:
        out = out[::int(math.ceil(len(out) / 600.0))]
    if len(out) < 3 or S.E.aire(out) < 1e-8:
        return None
    return out


def _contours(geo, mesh, k, aire):
    """Contour d'une surface vue de dessus : le bord et les trous, [[x, y], ...] par boucle, en
    mètres. Une surface seule donne ses bords exacts ; une polysurface, un volume ou un maillage,
    la silhouette de son maillage. Rien si le contour ne se lit pas (aire : celle relevée par la
    grille, pour écarter un contour qui n'est pas celui de la surface vue de dessus)."""
    def bon(bords):
        return bool(bords) and S.Zone(bords).aire() >= 0.6 * aire

    try:
        if isinstance(geo, rg.Surface):
            geo = geo.ToBrep()
        if isinstance(geo, rg.Brep) and geo.Faces.Count == 1:
            bords = []
            for boucle in geo.Faces[0].Loops:
                if boucle.LoopType not in (rg.BrepLoopType.Outer, rg.BrepLoopType.Inner):
                    continue
                c = boucle.To3dCurve()
                if c is None:
                    bords = []
                    break
                ok, pl = c.TryGetPolyline()
                if not ok:
                    plc = c.ToPolyline(0.005 * k, math.radians(5.0), 0.0, 0.0)
                    ok, pl = plc.TryGetPolyline() if plc is not None else (False, None)
                b = _boucle([pl[i] for i in range(pl.Count)], k) if ok else None
                if b is not None:
                    bords.append(b)
            if bon(bords):
                return bords
        if mesh is not None and mesh.Faces.Count <= 200000:
            bords = [_boucle([pl[i] for i in range(pl.Count)], k) for pl in (mesh.GetOutlines(rg.Plane.WorldXY) or [])]
            bords = [b for b in bords if b is not None]
            if bon(bords):
                return bords
    except Exception as ex:
        print("Végétation : contour de la surface illisible (%s) ; le rectangle englobant sert d'emprise." % ex)
    return []


def lire_supports(doc, ids):
    """Objets Rhino -> (supports en mètres, refus expliqués). Un élément de ids : un identifiant, un
    objet, ou (identifiant, face) pour une face seule d'une polysurface ou d'un volume."""
    k = core.unit_factor(doc)
    supports, refus, points, noms = [], [], [], []
    for oid in ids:
        oid, face = lien(oid)
        obj = (doc.Objects.FindId(oid) if oid is not None else None) if not isinstance(oid, rdo.RhinoObject) else oid
        if obj is None:
            refus.append("objet introuvable dans le document : effacé, ou désigné dans un autre document ouvert")
            continue
        geo = obj.Geometry
        if isinstance(geo, rg.Point):
            p = geo.Location
            points.append([p.X / k, p.Y / k, p.Z / k])
            noms.append(str(obj.Id))
        elif isinstance(geo, rg.Curve):
            L = geo.GetLength()
            if L < 1e-6 * k:
                refus.append("courbe de longueur nulle")
                continue
            n = int(max(8, min(600, L / (0.25 * k))))
            ok, pl = geo.TryGetPolyline()
            if ok:
                pts = [pl[i] for i in range(pl.Count)]
            else:
                ts = geo.DivideByCount(n, True)
                pts = [geo.PointAt(t) for t in ts] if ts else []
            ferme = bool(geo.IsClosed)
            if ferme and len(pts) > 1 and pts[0].DistanceTo(pts[-1]) < 1e-6 * k:
                pts = pts[:-1]
            if len(pts) < 2:
                refus.append("courbe inutilisable")
                continue
            supports.append({"type": "ligne", "ferme": 1 if ferme else 0, "id": str(obj.Id),
                             "pts": [[round(p.X / k, 5), round(p.Y / k, 5), round(p.Z / k, 5)] for p in pts]})
        else:
            if face is not None:
                b = geo if isinstance(geo, rg.Brep) else (geo.ToBrep() if isinstance(geo, rg.Surface) else None)
                if b is None or face < 0 or face >= b.Faces.Count:
                    refus.append("la face désignée n'existe plus sur cet objet : la désigner de nouveau")
                    continue
                if b.Faces.Count > 1:
                    geo = b.Faces[face].DuplicateFace(False)
                else:
                    face = None
            m = _mesh_de(geo)
            g = _grille(m, k) if m is not None else None
            if g is None:
                refus.append(("face verticale ou vide : rien à planter vu de dessus (désigner une face tournée vers "
                              "le haut)" if face is not None else "surface verticale ou vide : rien à planter vu de dessus")
                             if m is not None else "objet qui n'est ni un point, ni une courbe, ni une surface")
                continue
            g["type"], g["id"] = "surface", str(obj.Id)
            if face is not None:
                g["face"] = int(face)
            bords = _contours(geo, m, k, S.aire_grille(g))
            if bords:
                g["bords"] = bords
            supports.append(g)
    if points:
        supports.insert(0, {"type": "points", "pts": points, "ids": noms})
    return supports, refus


def _origine(supports):
    s = supports[0]
    if s["type"] == "surface":
        z = [v for v in s["z"] if v is not None]
        return (s["x0"], s["y0"], min(z))
    return tuple(s["pts"][0])


def _deplacer(supports, o):
    """Supports ramenés à l'origine o (la plantation est un bloc inséré en o)."""
    out = []
    for s in supports:
        s = dict(s)
        if s["type"] == "surface":
            s["x0"], s["y0"] = round(s["x0"] - o[0], 5), round(s["y0"] - o[1], 5)
            s["z"] = [None if v is None else round(v - o[2], 4) for v in s["z"]]
            if s.get("bords"):
                s["bords"] = [[[round(q[0] - o[0], 4), round(q[1] - o[1], 4)] for q in b] for b in s["bords"]]
        else:
            s["pts"] = [[round(p[0] - o[0], 5), round(p[1] - o[1], 5), round(p[2] - o[2], 5)] for p in s["pts"]]
        out.append(s)
    return out


def _bords(s):
    """Contours d'un support à remplir, vus de dessus : le bord, puis les trous."""
    if s["type"] != "surface":
        return [[[p[0], p[1]] for p in s["pts"]]]
    if s.get("bords"):
        return s["bords"]
    x0, y0, x1, y1 = s["x0"], s["y0"], s["x0"] + s["dx"] * (s["nx"] - 1), s["y0"] + s["dy"] * (s["ny"] - 1)
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]


def _a_remplir(s, values):
    return s["type"] == "surface" or bool(s["type"] == "ligne" and s.get("ferme") and (values.get("ferme") or "massif") == "massif")


def suivre(values, monde, o0):
    """Réglages de la plantation reportés sur ses supports relus. monde : supports dans le repère du dessin ; o0 : origine de la
    plantation quand elle allait avec les anciens. Rend (réglages, nouvelle origine).
    values["depart"] : pour chaque support à remplir qui a changé de forme, le contour du premier semis et son repère d'aujourd'hui ;
    absent tant que le contour est celui de la pose. Revenir au contour d'avant redonne donc exactement les réglages d'avant."""
    values = dict(values)
    avant, departs = values.get("supports") or [], values.get("depart") or []
    o = _origine(monde)
    neufs = _deplacer(monde, o)
    if len(avant) != len(neufs) or any(a["type"] != b["type"] for a, b in zip(avant, neufs)):
        par_nom = dict(((s.get("id"), s.get("face")), i) for i, s in enumerate(avant) if s.get("id"))
        rangs = [par_nom.get((s.get("id"), s.get("face"))) for s in neufs]
    else:
        rangs = list(range(len(neufs)))
    out = []
    for s, m, i in zip(neufs, monde, rangs):
        if i is None or not _a_remplir(s, values) or not _a_remplir(avant[i], values):
            out.append(None)
            continue
        d = departs[i] if i < len(departs) and departs[i] else {"bords": _bords(avant[i]), "cale": [0.0, 0.0, 0.0]}
        points = lambda bords: [(q[0], q[1], 0.0) for b in bords for q in b]
        cur = points(_bords(m))
        f0 = [o0[0] + d["cale"][0], o0[1] + d["cale"][1], 0.0, d["cale"][2]]
        f, tout = C.raccorder(points(d["bords"]), cur, f0)
        if not tout:
            mv, bloc = C.raccorder([(q[0] + o0[0], q[1] + o0[1], 0.0) for q in points(_bords(avant[i]))], cur, C.NUL)
            f = C.composer(mv, f0) if bloc else f
        cale = [round(f[0] - o[0], 6), round(f[1] - o[1], 6), round(f[3], 6)]
        nul = max(abs(cale[0]), abs(cale[1])) < 5e-5 and abs(cale[2]) < 1e-5
        out.append(None if tout and nul else {"bords": d["bords"], "cale": [0.0, 0.0, 0.0] if nul else cale})
    if C.pareil(avant, neufs, 3e-5):
        neufs = avant                     # seulement déplacée : mêmes réglages au chiffre près, même bloc
    values["supports"] = neufs
    values.pop("depart", None)
    if any(out):
        values["depart"] = out
    return values, o


# ----------------------------------------------------------------------------
# Plantation
# ----------------------------------------------------------------------------
def _borne(param, x, lim):
    lo, hi, pas = lim
    x = M.garde_fou(param, x, (lo, hi))
    if pas:
        x = round(x / pas) * pas
    return x


def positions(values, rayons=None, parts=None):
    """[(x, y, z, u, v, type, bord)] des sujets (mètres, repère de la plantation), selon les supports.
    rayons, parts : rayon à tenir du bord et proportion de chaque essence du mélange (massifs) ;
    type : essence tirée par le semis, bord : distance au bord de l'emprise (None hors massif)."""
    return [q[:7] for q in _tirages(values, rayons, parts) if q[0] is not None]


def _tirages(values, rayons=None, parts=None):
    """Comme positions, avec en plus : le numéro du sujet, l'angle dont son contour a tourné (degrés) et le rang de son support.
    Un sujet sorti de son contour est rendu avec x à None (voir gdl_vegetation_pose.poursuivre)."""
    graine = int(values.get("graine") or 0) * 31 + 7
    loi = M.loi(values)
    lim = BORNES["densite"]
    module = bool(M.lire(values.get("modulation"))["actif"]) or \
        (isinstance(values.get("modulation"), dict) and values["modulation"].get("version") == 2
         and values["modulation"].get("actif"))

    def facteur(u, v=0.0, p=None):
        d = loi(ROLE, 0, 0, u, v, {"densite": 1.0}, p).get("densite", 1.0)
        return _borne("densite", d, lim)

    entraxe = max(0.02, _f(values, "entraxe", 1.0))
    densite, dmin = _f(values, "densite", 1.0) / 100.0, max(0.0, _f(values, "distance", 0.0))
    out = []
    departs = values.get("depart") or []

    def ajouter(L, ns, angle=0.0):
        out.extend((q if len(q) == 8 else q + (i,)) + (angle, ns) for i, q in enumerate(L))

    for ns, s in enumerate(values.get("supports") or []):
        d = departs[ns] if ns < len(departs) and not module else None
        if d and _a_remplir(s, values):
            if s["type"] == "surface":
                z, large = 0.0, bool(s.get("bords"))
                z_de = lambda x, y, s=s, large=large: S.altitude_grille(s, x, y, large)
            else:
                z, z_de = sum(p[2] for p in s["pts"]) / float(len(s["pts"])), None
            ajouter(S.poursuivre(_bords(s), d["bords"], [d["cale"][0], d["cale"][1], 0.0, d["cale"][2]], densite, dmin, graine + ns,
                                 None, _f(values, "marge", 0.0), z_de, z, rayons, parts), ns, d["cale"][2])
            continue
        if s["type"] == "points":
            n = len(s["pts"])
            ajouter([(p[0], p[1], p[2], i / float(n - 1) if n > 1 else 0.0, 0.0, None, None) for i, p in enumerate(s["pts"])], ns)
        elif s["type"] == "ligne":
            if s.get("ferme") and (values.get("ferme") or "massif") == "massif":
                z = sum(p[2] for p in s["pts"]) / float(len(s["pts"]))
                ajouter(S.massif(s["pts"], densite, dmin, graine + ns, facteur if module else None,
                                 _f(values, "marge", 0.0), None, z, rayons, parts), ns)
            else:
                pts = list(s["pts"]) + ([s["pts"][0]] if s.get("ferme") else [])
                al = S.le_long(pts, entraxe, (lambda u, p: facteur(u, 0.0, p)) if module else None)
                if s.get("ferme") and len(al) > 1:
                    al = al[:-1]   # contour fermé : le dernier sujet retomberait sur le premier
                ajouter(al, ns)
        else:
            ajouter(S.sur_grille(s, densite, dmin, graine + ns, facteur if module else None,
                                 _f(values, "marge", 0.0), rayons, parts), ns)
        if len(out) > MAX_SUJETS:
            print("Végétation : plus de %d sujets, plantation arrêtée là (baisser la densité)." % MAX_SUJETS)
            return out[:MAX_SUJETS]
    return out


def _semes(values, rayons, parts):
    """[(tirage, x, y, z, u, v, type, bord, angle)] des sujets plantés ; tirage : le hasard dont viennent son essence, sa taille, sa rotation
    et sa variante, dans cet ordre. Un par support, pour que l'allure des plantes de l'un ne dépende pas du nombre de plantes de l'autre."""
    graine = int(values.get("graine") or 0)
    suites = {0: random.Random(graine * 131 + 3)}
    for x, y, z, u, v, tp, bord, num, angle, ns in _tirages(values, rayons, parts):
        if isinstance(num, int):
            if ns not in suites:
                suites[ns] = random.Random((graine * 131 + 3) * 1009 + ns)
            rnd = suites[ns]
        else:                      # sujet ajouté dans un vide : son allure ne dépend que de sa place
            rnd = random.Random(int(C.hasard(graine, ns, *num) * 2147483647))    # sous 2^31 : au-delà, IronPython change de graine à chaque lancement
        if x is None:              # sorti du contour : ses tirages sont faits quand même, les suivants gardent leur allure
            for _t in range(3 if values.get("rotation", 1) else 2):
                rnd.random()
            continue
        yield rnd, x, y, z, u, v, tp, bord, angle


def planter(doc, values):
    """[(définition de variante, transformation)] des sujets, en unités du modèle, et un bilan."""
    t0 = time.time()
    k = core.unit_factor(doc)
    melange = _melange_de(values)
    cle0 = melange[0][0]
    rapport = _f(values, "hauteur", V.ESPECES[cle0]["hauteur"]) / V.ESPECES[cle0]["hauteur"]
    detail = values.get("detail") or "intermediaire"
    nvar = max(1, min(8, int(values.get("variantes") or 4)))
    graine = int(values.get("graine") or 0)
    feuillage, saison = _f(values, "feuillage", 1.0), values.get("saison") or "ete"
    courbure0 = _f(values, "courbure", 1.0)
    tv = max(0.0, min(0.9, _f(values, "taille_v", 0.0) / 100.0))
    loi = M.loi(values)
    lim = bornes(values)
    M.remettre_bornes()
    blocs = {}

    def defs(cle, courbure, niveau):
        c = (cle, round(courbure, 3), niveau)
        if c not in blocs:
            blocs[c] = variantes(doc, cle, niveau, nvar, graine, c[1], feuillage, saison)
        return blocs[c]
    niveau0 = NIVEAUX.index(detail) + 1 if detail in NIVEAUX else 2
    avant = set(STATS)
    out = []
    # rien ne dépasse d'un massif : une touffe reste à son rayon réel du bord ; un arbre ou un
    # arbuste y a son pied (rayon nul), sa couronne peut le déborder
    proportions = [p for _c, p in melange]
    rayons = []
    for cle_m, _p in melange:
        r = 0.0
        if V.ESPECES[cle_m]["genre"] == "touffe":
            r = max([rayon_bloc(d, k) for d in defs(cle_m, courbure0, NIVEAUX[niveau0 - 1])] or [0.0]) * rapport
        rayons.append(r)
    reduits = 0
    for i, (rnd, x, y, z, u, v, tp, bord, angle) in enumerate(_semes(values, rayons, proportions)):
        ic = tp if tp is not None else S.choisir(proportions, rnd)
        cle = melange[ic][0]
        nominal = V.ESPECES[cle]["hauteur"]
        h0 = nominal * rapport
        vals = loi(ROLE, i, 0, u, v, {"hauteur": h0, "courbure": courbure0, "essence": ic + 1,
                                      "detail": niveau0}, (x, y, z))
        h = vals.get("hauteur", h0)
        ie = max(0, min(len(melange) - 1, int(round(vals.get("essence", ic + 1))) - 1))
        if ie != ic:   # essence choisie par la modulation : sa hauteur type, sauf hauteur modulée
            cle = melange[ie][0]
            nominal = V.ESPECES[cle]["hauteur"]
            if h == h0:
                h = nominal * rapport
            h0 = nominal * rapport
        niveau = NIVEAUX[max(0, min(len(NIVEAUX) - 1, int(round(vals.get("detail", niveau0))) - 1))]
        if h != h0:   # hauteur modulée : bornée en proportion de la hauteur réglée de cette essence
            h = _borne("hauteur", h, (lim["hauteur"][0] * nominal / V.ESPECES[cle0]["hauteur"],
                                      lim["hauteur"][1] * nominal / V.ESPECES[cle0]["hauteur"], 0.0))
        courbure = vals.get("courbure", courbure0)
        if courbure != courbure0:
            courbure = _borne("courbure", courbure, lim["courbure"])
        ech = (h / nominal) * (1.0 + tv * (2 * rnd.random() - 1))
        if "echelle" in vals:
            ech *= _borne("echelle", vals["echelle"], lim["echelle"])
        rot = (2 * math.pi * rnd.random() if values.get("rotation", 1) else 0.0) \
            + math.radians(vals.get("rotation", 0.0) + angle)
        ds = defs(cle, courbure, niveau)
        if not ds:
            continue
        d = ds[int(rnd.random() * len(ds)) % len(ds)]
        if bord is not None and V.ESPECES[cle]["genre"] == "touffe":
            # dernier garde-fou, quelles que soient la variante, la variation de taille et la modulation
            r = rayon_bloc(d, k) * ech
            if r > bord:
                if bord < 0.2 * r:
                    continue
                if bord < 0.8 * r:
                    reduits += 1
                ech *= bord / r
        xf = core.xf_mul(rg.Transform.Translation(x * k, y * k, z * k),
                         rg.Transform.Rotation(rot, rg.Vector3d.ZAxis, rg.Point3d.Origin),
                         rg.Transform.Scale(rg.Point3d.Origin, ech))
        out.append((d, xf))
    noms = set(d.Name for ds in blocs.values() for d in ds)
    nouveaux = [STATS[n] for n in noms if n in STATS and n not in avant]
    bilan = {"sujets": len(out), "blocs": len(noms), "essences": len(set(c[0] for c in blocs)),
             "faces_bloc": max([_faces(doc, n) for n in noms] or [0]),
             "generes": len(nouveaux), "temps_generation": sum(t for _f_, t in nouveaux),
             "temps": time.time() - t0, "bornes": M.message_bornes(), "reduits": reduits}
    return out, bilan


def _faces(doc, nom):
    if nom in STATS:
        return STATS[nom][0]
    d = doc.InstanceDefinitions.Find(nom)
    n = 0
    if d is not None:
        for o in d.GetObjects():
            if isinstance(o.Geometry, rg.Mesh):
                n += o.Geometry.Faces.Count
    return n


def annoncer(bilan):
    print("Végétation : %d sujet%s, %d essence%s, %d bloc%s (%d faces au plus par bloc) ; "
          "%d bloc%s généré%s en %.2f s, pose en %.2f s."
          % (bilan["sujets"], "s" if bilan["sujets"] > 1 else "", bilan["essences"],
             "s" if bilan["essences"] > 1 else "", bilan["blocs"], "s" if bilan["blocs"] > 1 else "",
             bilan["faces_bloc"], bilan["generes"], "s" if bilan["generes"] > 1 else "",
             "s" if bilan["generes"] > 1 else "", bilan["temps_generation"], bilan["temps"]))
    if bilan.get("reduits"):
        print("Végétation : emprise étroite pour cette essence, %d sujet%s réduit%s pour ne pas en dépasser."
              % (bilan["reduits"], "s" if bilan["reduits"] > 1 else "", "s" if bilan["reduits"] > 1 else ""))
    if bilan["bornes"]:
        print(bilan["bornes"])


def _contenu(sujets):
    return [rg.InstanceReferenceGeometry(d.Id, xf) for d, xf in sujets], [rdo.ObjectAttributes() for _s in sujets]


def _titre(values, n):
    return "Végétation : %s, %d sujets" % (_noms(values), n)


def definition(doc, spec_, values):
    """Bloc de la plantation (un bloc de blocs). Rend (index, nom, bilan)."""
    nom = core._def_name(ID, values, VERSION)
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return d.Index, nom, None
    sujets, bilan = planter(doc, values)
    if not sujets:
        return -1, nom, bilan
    geoms, attrs = _contenu(sujets)
    idx = doc.InstanceDefinitions.Add(nom, _titre(values, len(sujets)), rg.Point3d.Origin, geoms, attrs)
    return idx, nom, bilan


def poser(doc, spec_, values, origine, ids=()):
    """Pose la plantation (bloc inséré à l'origine des supports). Rend l'identifiant, ou None."""
    idx, _nom, bilan = definition(doc, spec_, values)
    if idx < 0:
        print("Végétation : aucun sujet à planter (densité nulle, ou contour plus petit que la distance minimale).")
        return None
    k = core.unit_factor(doc)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    xf = rg.Transform.Translation(origine[0] * k, origine[1] * k, origine[2] * k)
    if ids:
        liens = [ecrire_lien(i) for i in ids]
        attr.SetUserString(SUPPORT, ",".join(liens))
        gdl_suivi.ecrire(doc, attr, liens, xf)
    oid = gdl_suivi.signer(doc, doc.Objects.AddInstanceObject(idx, xf, attr))
    if bilan:
        annoncer(bilan)
    doc.Views.Redraw()
    return oid


FILTRE = None


INVITE = ("Où planter : courbe fermée ou surface à remplir, courbe à longer, ou points (un sujet chacun) ; "
          "sur un volume, cliquez la face à planter")
ADMIS = (rg.Point, rg.Curve, rg.Brep, rg.Surface, rg.Mesh)


def designer(doc):
    """Supports désignés par l'utilisateur : [(identifiant, face ou None)].
    Des objets déjà sélectionnés sont pris entiers. Sinon on clique : sur un volume fermé, c'est la
    face cliquée qui est prise (comme pour la disposition dans une emprise, gdl_disposer.designer) ;
    une surface seule, un maillage ou une polysurface ouverte (terrain en plusieurs nappes) sont
    pris entiers. Pour planter tout un volume vu de dessus, le sélectionner avant la commande."""
    import Rhino.Input.Custom as ric
    pre = [o for o in doc.Objects.GetSelectedObjects(False, False) if isinstance(o.Geometry, ADMIS)]
    if pre:
        return [(o.Id, None) for o in pre]
    go = ric.GetObject()
    go.SetCommandPrompt(INVITE)
    go.GeometryFilter = rdo.ObjectType.Point | rdo.ObjectType.Curve | rdo.ObjectType.Surface | rdo.ObjectType.Mesh
    go.SubObjectSelect = True
    go.GroupSelect = True
    go.EnablePreSelect(True, True)
    go.DeselectAllBeforePostSelect = False
    if go.GetMultiple(1, 0) != Rhino.Input.GetResult.Object:
        return []
    out = []
    for i in range(go.ObjectCount):
        ref = go.Object(i)
        obj = doc.Objects.FindId(ref.ObjectId)
        if obj is None:
            continue
        geo, face = obj.Geometry, None
        try:
            ci = ref.GeometryComponentIndex
            if ci.ComponentIndexType == rg.ComponentIndexType.BrepFace and ci.Index >= 0:
                face = int(ci.Index)
        except Exception:
            face = None
        if face is not None:
            b = geo if isinstance(geo, rg.Brep) else (geo.ToBrep() if isinstance(geo, rg.Surface) else None)
            if b is None or b.Faces.Count < 2 or not b.IsSolid:
                face = None
        if (obj.Id, face) not in out:
            out.append((obj.Id, face))
    return out


def creer(spec_, cid=None, values=None):
    """Nouvelle plantation : on choisit la géométrie existante (déjà sélectionnée, ou à désigner),
    puis les réglages. cid : support déjà désigné, ou leur liste — un identifiant, ou (identifiant,
    face) pour une face seule d'un volume."""
    doc = sc.doc
    ids = (cid if isinstance(cid, list) else [cid]) if cid else designer(doc)
    if not ids:
        print("Végétation : rien à planter. Tracez d'abord une courbe fermée à remplir, une courbe à longer ou un point, puis relancez "
              "la commande et désignez-les.")
        return None
    supports, refus = lire_supports(doc, ids)
    for r in refus:
        print("Végétation : objet refusé (%s)." % r)
    if not supports:
        return None
    o = _origine(supports)
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    values["supports"] = _deplacer(supports, o)
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    return poser(doc, spec_, values, o, ids)


# ----------------------------------------------------------------------------
# La plantation suit ses supports (gdl_suivi)
# ----------------------------------------------------------------------------
def _liens(obj):
    return [i.strip() for i in (obj.Attributes.GetUserString(SUPPORT) or "").split(",") if i.strip()]


def _reglages(obj):
    try:
        return json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    except ValueError:
        return {}


def relire(doc, liens, values, pose):
    """Supports de la plantation dans le repère du dessin ; un support effacé garde son dernier tracé. Lève gdl_lien.Refus."""
    k = core.unit_factor(doc)
    o0 = (pose[0, 3] / k, pose[1, 3] / k, pose[2, 3] / k)
    avant = values.get("supports") or []
    anciens = _deplacer(avant, (-o0[0], -o0[1], -o0[2]))
    points = next((s for s in anciens if s["type"] == "points"), None)
    noms = (points or {}).get("ids") or []
    if points and not noms:                      # posée avant que les points soient notés : les liens qui ne sont pas d'un autre support
        pris = [str(s.get("id")).lower() for s in anciens]
        noms = [l for l in liens if l.partition("|")[0].lower() not in pris]
    out, pts, ids = [], [], []
    for lien_ in liens:
        g, face = gdl_suivi.separer(lien_)
        o = gdl_suivi.objet(doc, lien_)
        if o is not None:
            s, refus = lire_supports(doc, [(o, face)])
            if refus:
                raise gdl_lien.Refus(refus[0])
            s = s[0]
        else:
            s = next((a for a in anciens if a.get("id") and a["id"].lower() == str(g).lower() and a.get("face") == face), None)
            i = next((i for i, n in enumerate(noms) if n.lower() == str(g).lower()), None)
            if s is None and points and i is not None and i < len(points["pts"]):
                s = {"type": "points", "pts": [points["pts"][i]], "ids": [str(g)]}
            if s is None:
                continue
        if s["type"] == "points":
            pts += s["pts"]
            ids += s["ids"]
        else:
            out.append(s)
    if pts:
        out.insert(0, {"type": "points", "pts": pts, "ids": ids})
    if not out:
        raise gdl_lien.Refus("ses points, courbes ou surfaces n'existent plus")
    if len(out) == len(avant) and any(_a_remplir(a, values) and b["type"] == "ligne" and not b.get("ferme") for a, b in zip(avant, out)):
        raise gdl_lien.Refus("le contour n'est plus fermé, il n'entoure plus rien à planter")
    return out, o0


def _refaire(doc, obj, liens, pose):
    values = _reglages(obj)
    values, o = suivre(values, *relire(doc, liens, values, pose))
    spec_ = spec(values.get("espece") or "chene") or spec()
    xf = gdl_suivi.repere(doc, o)
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec_, values)
    attr.SetUserString(SUPPORT, ",".join(liens))
    gdl_suivi.ecrire(doc, attr, liens, xf)
    new_id = gdl_suivi.refaire_bloc(doc, obj, core._def_name(ID, values, VERSION), _titre(values, len(values["supports"])).partition(",")[0],
                                    lambda: _contenu(planter(doc, values)[0]), xf, attr)
    if new_id is None:
        raise gdl_lien.Refus("aucun sujet n'y tient avec ces réglages")
    return new_id


def prendre_lien(doc, curve_ids=None):
    """Appelé par gdl_lien : les plantations dont un support a changé sont refaites."""
    return gdl_suivi.prendre(doc, curve_ids, ID, _liens, _refaire, u"la végétation")


def modifier(oid, choisir_type=None):
    """Plantation posée : rouvre ses réglages et la replante, sur ses points, courbes ou surfaces relus. Une plantation posée avant
    qu'elle suive son contour reçoit le lien ici."""
    doc = sc.doc
    obj = doc.Objects.FindId(oid)
    if obj is None:
        return None
    cur = _reglages(obj)
    spec_ = spec(cur.get("espece") or "chene")
    base = core.defaults_of(spec_["tabs"], spec_["general"])
    base.update(cur)
    xf, liens = obj.InstanceXform, _liens(obj)
    if liens:
        voisins = [o for o, _l in gdl_lien.objets_lies(doc) if o.Attributes.GetUserString(core.USER_ID) == ID]
        liens, pose, seul = gdl_suivi.situer(doc, obj, liens, voisins)
        if seul or not any(gdl_suivi.objet(doc, l) is not None for l in liens):
            if not seul:
                print("Végétation : la géométrie d'origine n'existe plus ; la plantation garde son tracé.")
            liens = []
        else:
            try:
                base, o = suivre(base, *relire(doc, liens, base, pose))
                xf = gdl_suivi.repere(doc, o)
            except gdl_lien.Refus as ex:
                print("Végétation : %s ; la plantation garde son tracé." % ex)
                liens = []
    spec_, values, remplacee = core.options_ou_type(spec_, base, doc, choisir_type)
    if values is None:
        return remplacee
    if values.get("graine") != base.get("graine"):
        values.pop("depart", None)       # autre tirage demandé : semis neuf dans le contour d'aujourd'hui
    idx, _nom, bilan = definition(doc, spec_, values)
    if idx < 0:
        print("Végétation : aucun sujet à planter avec ces réglages ; plantation inchangée.")
        return None
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec_, values)
    if liens:
        attr.SetUserString(SUPPORT, ",".join(liens))
        gdl_suivi.ecrire(doc, attr, liens, xf)
    new_id = gdl_suivi.poser_definition(doc, obj, idx, xf, attr)
    if liens:
        gdl_suivi.signer(doc, new_id)
    try:
        purger(doc)
    except Exception as ex:
        print("Végétation : ménage des anciens blocs impossible (%s)." % ex)
    if bilan:
        annoncer(bilan)
    rs.SelectObject(new_id)
    doc.Views.Redraw()
    return new_id
