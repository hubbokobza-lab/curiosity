# -*- coding: utf-8 -*-
"""Niveau d'un objet de la bibliothèque, partagé par le sélecteur Rhino et le diagnostic.

- Essentiel : ce qu'un utilisateur humain cherche (mobilier, équipement, éclairage, extérieur).
  Seul niveau visible par défaut.
- Avancé : éléments de construction et équipements techniques. Cachés par défaut, affichés
  avec la coche « Avancé ». Restent disponibles, par exemple pour une IA.
- Écarté : non-objets (gabarits, composants de mur-rideau, RoofMaker), jamais proposés.
- Supprimé : objets sans géométrie hors d'Archicad (ils ne font que creuser ou habiller un mur,
  ou dépendent d'un profil du projet) ; absents du catalogue, des objets publiés et du diagnostic.

Exceptions objet par objet : tri_manuel.csv (Nom;Décision;Motif), à la racine du projet.
"""
from __future__ import division, print_function, absolute_import
import io
import os, re, csv, unicodedata

ESSENTIEL, AVANCE, ECARTE, SUPPRIME = "Essentiel", "Avancé", "Écarté", "Supprimé"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# Remplacé par rhino/gdl_lib.py quand les objets viennent d'une Release téléchargée.
MANUEL_FILE = os.path.join(ROOT, "tri_manuel.csv")

SOUS_SECTION = {
    "Eléments de construction": (AVANCE, "Élément de construction (charpente, profilés, murs, toiture…)"),
    "Constructions spéciales": (AVANCE, "Élément de construction"),
    "Mécanique": (AVANCE, "Équipement technique (CVC, sécurité incendie, énergie)"),
    "Bibliothèque RoofMaker": (ECARTE, "Outil de toiture lié au moteur Archicad"),
    "Modèles LPM": (SUPPRIME, "Gabarits vides du Library Part Maker"),
}
CATEGORIE = {
    "Foyers, fours, cheminées": (ESSENTIEL, ""),
    "Formes basiques": (AVANCE, "Formes primitives : Rhino les fait nativement"),
    "Sports": (AVANCE, "Terrains et équipements sportifs"),
    "Cadre": (ECARTE, "Composant de mur-rideau"),
    "Panneau": (ECARTE, "Composant de mur-rideau (Panneau / Porte / Fenêtre MR)"),
}
# Poteaux, lisses, panneaux de 1.9 Garde-corps : posés ensemble par le type Garde-corps (rhino/gdl_garde_corps.py)
COMPOSANT_GC = (AVANCE, "Composant de garde-corps, posé le long d'une courbe par le type Garde-corps")
_ANCIENS = {"garder": ESSENTIEL, "écarter": AVANCE, "à discuter": AVANCE}
_MANUEL = None


def _clean(n):
    n = unicodedata.normalize("NFC", n).strip()
    n = re.sub(r"^\d+(\.\d+)?\s*", "", n)
    return n[:-3] if n.endswith(" 27") else n


def manuel():
    global _MANUEL
    if _MANUEL is None:
        _MANUEL = {}
        fn = MANUEL_FILE
        if os.path.exists(fn):
            # Lecture à la main : dans Rhino 7 (IronPython 2.7), csv + io.open plantent sur les
            # accents quand le fichier n'a pas de marqueur de début (BOM).
            with io.open(fn, "rb") as f:
                txt = f.read().decode("utf-8")
            if txt[:1] == u"\ufeff":
                txt = txt[1:]
            lignes = [l for l in txt.replace(u"\r", u"").split(u"\n") if l.strip()]
            cols = [c.strip() for c in lignes[0].split(u";")] if lignes else []
            for l in lignes[1:]:
                r = dict(zip(cols, [c.strip() for c in l.split(u";")]))
                if True:
                    nom = _clean(r.get("Nom", ""))
                    dec = (r.get("Décision") or "").strip()
                    dec = _ANCIENS.get(dec.lower(), dec)
                    if nom and dec in (ESSENTIEL, AVANCE, ECARTE, SUPPRIME):
                        _MANUEL[nom] = (dec, (r.get("Motif") or "").strip() + " (manuel)")
    return _MANUEL


def niveau(path):
    """(niveau, motif) d'un objet à partir de son dossier HSF."""
    parts = unicodedata.normalize("NFC", path).replace(os.sep, "/").split("/")
    nom, cat = _clean(parts[-1]), _clean(parts[-2])
    if nom in manuel():
        return manuel()[nom]
    # avant CATEGORIE : « Panneau » y désigne les panneaux de mur-rideau
    if any(_clean(p) == "Garde-corps" for p in parts[:-1]):
        return COMPOSANT_GC
    if cat in CATEGORIE:
        return CATEGORIE[cat]
    for p in parts[:-1]:
        if _clean(p) in SOUS_SECTION:
            return SOUS_SECTION[_clean(p)]
    return ESSENTIEL, ""
