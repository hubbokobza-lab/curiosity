# -*- coding: utf-8 -*-
"""Tableaux d'un mur : une image par place, sans répétition, et le dossier d'images de l'utilisateur.   Lancé par tools/test_tableaux.py."""
from __future__ import division, print_function
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import time
import traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto  # noqa: F401
import Rhino
import Rhino.Geometry as rg
CODE = sys.argv[1]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
K = 100.0
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
doc.ModelAbsoluteTolerance = 1e-3
import curiosity
import gdl_cadre as C
import gdl_cadre_images as IMG
import gdl_core as core

fautes = []
TEMP = tempfile.mkdtemp()
IMG._cache = lambda: TEMP                      # rien n'est lu ni écrit dans le dossier de l'utilisateur


def dit(ok, quoi):
    print((u"  ok      " if ok else u"  FAUTE   ") + quoi)
    if not ok:
        fautes.append(quoi)


def png(f, w, h):
    """En-tête PNG : la taille suffit au tirage."""
    with io.open(f, "wb") as s:
        s.write(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00" + b"\x00" * 3000)


def fausse(l, journal=None):
    if l.get("chemin"):
        return l["chemin"]
    f = os.path.join(TEMP, l["fichier"])
    if not os.path.exists(f):
        png(f, int(l["largeur"]), int(l["hauteur"]))
    return f


IMG.fichier = fausse                           # sans réseau
REFUS = set()


def refus():
    """Une image sur trois refusée par son musée, puis toutes : aucun tableau vide, et pas de répétition tant qu'une autre image arrive."""
    import gdl_cadres
    vrai = IMG.fichier

    def capricieux(l, journal=None):
        if l["id"] in REFUS:
            IMG._RATES[l["fichier"]] = time.time()
            return None
        return vrai(l, journal)
    IMG.fichier = capricieux
    IMG.sur_disque = lambda l: bool(l.get("chemin")) or os.path.exists(os.path.join(TEMP, l["fichier"]))      # sans la banque complète de travail/, si elle est là
    places = [({"A": .4, "ZZYZX": .5}, {})] * 20
    try:
        REFUS.update(l["id"] for i, l in enumerate(IMG.liste()) if i % 3 == 0)
        ids = [dict(t)["image"] for t in gdl_cadres.tirages(places, 1)]
        dit(len(set(ids)) >= 18 and not set(ids) & REFUS and all(ids), u"une image sur trois refusée : %d images pour 20 tableaux, aucun vide" % len(set(ids)))
        REFUS.update(l["id"] for l in IMG.liste())
        ids = [dict(t)["image"] for t in gdl_cadres.tirages(places, 2)]
        dit(all(IMG.sur_disque(IMG.par_id(i)) for i in ids), u"plus aucune image ne vient : celles qui sont déjà là servent")
    finally:
        REFUS.clear()
        IMG._RATES.clear()
        IMG.fichier = vrai


refus()


def mur(l, h):
    return doc.Objects.AddCurve(rg.Polyline([rg.Point3d(x * K, 0, z * K) for x, z in ((0, 0), (l, 0), (l, h), (0, h), (0, 0))]).ToNurbsCurve())


def images(oid):
    """Fichier de texture de chaque tableau posé par la disposition."""
    out = []

    def lire(idef, prof=0):
        for o in idef.GetObjects():
            if isinstance(o.Geometry, rg.InstanceReferenceGeometry):
                lire(doc.InstanceDefinitions.FindId(o.Geometry.ParentIdefId), prof + 1)
            elif o.Attributes.Name == "Image" or o.Attributes.Name == "Toile":
                t = doc.Materials[o.Attributes.MaterialIndex].GetBitmapTexture()
                out.append(t.FileName if t is not None else None)
    lire(doc.Objects.FindId(oid).InstanceDefinition)
    return out


def essai():
    oid = curiosity.poser("emprise:cadres", mur(7.0, 2.6))[0]
    a = images(oid)
    dit(len(a) > 12 and None not in a and len(set(a)) == len(a), u"mur de 7 m : %d tableaux, %d images différentes" % (len(a), len(set(a))))
    memes = dict(element_a="gdl:gen:Cadre : Baguette chêne", tailles_a="0.3x0.4", proportion_b=0.0, proportion_c=0.0, element_b="", element_c="")
    a = images(curiosity.poser("emprise:cadres", mur(6.0, 2.6), **memes)[0])
    dit(len(a) > 12 and len(set(a)) == len(a), u"tous de même taille : %d tableaux, %d images différentes" % (len(a), len(set(a))))
    d = os.path.join(TEMP, u"à moi")
    os.makedirs(d)
    for i in range(12):
        png(os.path.join(d, "vue %02d.png" % i), *((900, 1200) if i % 2 else (1200, 900)))
    io.open(os.path.join(d, "notes.txt"), "w").close()
    a = images(curiosity.poser("emprise:cadres", mur(6.0, 2.6), images="dossier", images_dossier=d, **memes)[0])
    emplois = [a.count(x) for x in set(a)]
    dit(a and all(os.path.dirname(x) == d for x in a) and len(set(a)) == 12 and max(emplois) - min(emplois) <= 1,
        u"dossier de 12 images : toutes servent, %d à %d fois pour %d tableaux" % (min(emplois), max(emplois), len(a)))
    # cadre seul
    vus = []
    for i in range(4):
        oid = curiosity.poser("cadre:Baguette chêne", (i * K, 500, 150))[0]
        vus.append(json.loads(doc.Objects.FindId(oid).Attributes.GetUserString(core.USER_PARAMS))["image"])
    dit(len(set(vus)) == 4, u"quatre cadres posés à la suite : %d images" % len(set(vus)))
    v = C.valeurs(0.3, 0.4, {"motif": "dossier", "dossier": d})
    dit(v["image"].startswith("dossier:") and C.chemin_image(v)[0].startswith(d), u"cadre seul sur un dossier : %s" % v["image"])
    png(os.path.join(d, "ajout.png"), 900, 1200)
    dit(C.contraindre(v)["image"] == v["image"], u"une image ajoutée au dossier ne change pas un cadre posé")
    dit(C.contraindre(dict(v, graine=7), "graine")["image"] in [l["id"] for l in IMG.du_dossier(d)], u"un autre tirage reste dans le dossier")
    dit(C.chemin_image(dict(v, dossier=os.path.join(TEMP, "absent")))[0] is None, u"dossier disparu : pas d'image, pas d'erreur")
    # cadre d'avant la 0.5.7 : la banque a grandi, son image reste
    vieux = dict(C.valeurs(0.3, 0.4, {"motif": "photo"}), image="photo-03-bridal-veil-yosemite")
    vieux.pop("tirage")
    dit(C.contraindre(vieux)["image"] == vieux["image"], u"cadre d'une version d'avant : il garde son image")
    dit(C.contraindre(C.contraindre(vieux), "graine")["image"] == vieux["image"], u"rouvert sans rien changer : de même")
    dit(C.contraindre(dict(C.contraindre(vieux), motif="peinture"), "motif")["image"].startswith("peinture"), u"autre motif : autre image")


try:
    essai()
except Exception:
    traceback.print_exc()
    fautes.append("arrêt")
shutil.rmtree(TEMP, True)
print(u"Tableaux : %d faute(s)" % len(fautes))
with io.open(sys.argv[2], "w") as f:
    f.write(u"%d" % len(fautes))
