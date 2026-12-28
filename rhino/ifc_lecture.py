# -*- coding: utf-8 -*-
"""
ifc_lecture : lit un fichier IFC et rend des éléments prêts à poser (maillage en mètres, classe, étage,
type, couleur, propriétés). Python pur, sans Rhino : la pose est dans gdl_ifc.py.

S'appuie sur IfcOpenShell (LGPL), qui demande Python 3 : Rhino 8 et 9 seulement. La bibliothèque n'est pas
livrée avec Curiosity ; elle s'installe à part, dans un dossier que l'on peut remplacer ou supprimer.
"""
from __future__ import division, print_function, absolute_import
import os, sys
import gdl_sync

IGNORER = ("IfcSpace", "IfcOpeningElement")
SANS_ETAGE = "Sans étage"
LOIN = 10000.0  # mètres : au-delà, Rhino affiche mal


# ---------------------------------------------------------------- IfcOpenShell
def version_paquet(py=None):
    """Version d'IfcOpenShell pour ce Python. La 0.8.4.post1 est la dernière pour Python 3.9 (Rhino 8)."""
    py = tuple(py or sys.version_info[:2])
    if py < (3, 9):
        return None
    return "0.8.4.post1" if py == (3, 9) else "0.9.0.post1"


def dossier_paquet():
    """Un dossier par version de Python, à côté des objets téléchargés par Curiosity."""
    return os.path.join(gdl_sync.dossier(), "ifc", "py%d%d" % tuple(sys.version_info[:2]))


def charger():
    """IfcOpenShell, pris dans le Python courant ou dans le dossier de Curiosity. ImportError s'il manque."""
    d = dossier_paquet()
    if os.path.isdir(d) and d not in sys.path:
        sys.path.append(d)  # en dernier : un numpy déjà présent dans Rhino garde la priorité
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.util.element
    import ifcopenshell.util.shape
    import ifcopenshell.util.unit
    return ifcopenshell


def executable_python():
    """Le programme Python de Rhino. sys.executable peut désigner Rhino lui-même : on cherche à côté."""
    v = "python%d.%d" % tuple(sys.version_info[:2])
    for base in (getattr(sys, "base_prefix", sys.prefix), sys.prefix):
        for nom in (v, os.path.join("bin", v), os.path.join("bin", "python3"), "python.exe"):
            p = os.path.join(base, nom)
            if os.path.isfile(p):
                return p
    return None


def commande_installation(python=None):
    return [python or executable_python() or "python3", "-I", "-m", "pip", "install", "--disable-pip-version-check",
            "--only-binary", ":all:", "--target", dossier_paquet(), "ifcopenshell==" + (version_paquet() or "")]


def installer():
    """Télécharge IfcOpenShell (environ 60 Mo) dans dossier_paquet(). Rend (réussi, message)."""
    import subprocess
    python = executable_python()
    if python is None:
        return False, "Programme Python de Rhino introuvable dans %s." % sys.prefix
    env = dict((k, v) for k, v in os.environ.items() if not k.startswith("PYTHON"))
    try:
        p = subprocess.run(commande_installation(python), env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=900)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return p.returncode == 0, p.stdout.decode("utf-8", "replace")[-1500:]


# ---------------------------------------------------------------- lecture
def lire_classes(texte):
    """« IfcSpace, IfcSite » -> ("IfcSpace", "IfcSite")."""
    return tuple(c for c in texte.replace(";", ",").replace(" ", ",").split(",") if c)


def ouvrir(chemin):
    return charger().open(chemin)


def unite(fichier):
    """Mètres par unité de longueur du fichier (0.001 pour des millimètres)."""
    return charger().util.unit.calculate_unit_scale(fichier)


def trier(fichier, ignorer=IGNORER):
    """(produits à convertir, {classe: nombre écarté}). Ignorer une classe écarte aussi ses sous-classes."""
    ignorer = [c.lower() for c in ignorer]
    schema = {}
    gardes, ecartes = [], {}
    for p in fichier.by_type("IfcProduct"):
        if not getattr(p, "Representation", None):
            continue
        classe = p.is_a()
        if classe not in schema:  # une fois par classe : la classe et ses classes mères
            schema[classe] = any(c.lower() in ignorer for c in _lignee(fichier, classe))
        if schema[classe]:
            ecartes[classe] = ecartes.get(classe, 0) + 1
        else:
            gardes.append(p)
    return gardes, ecartes


def _lignee(fichier, classe):
    d = charger().ifcopenshell_wrapper.schema_by_name(fichier.schema_identifier).declaration_by_name(classe)
    noms = []
    while d:
        d = d.as_entity()
        noms.append(d.name())
        d = d.supertype()
    return noms


def _texte(v):
    if v is None:
        return None
    if v is True or v is False:
        return "oui" if v else "non"
    if isinstance(v, (list, tuple)):
        return ", ".join(t for t in (_texte(x) for x in v) if t)
    if isinstance(v, float):
        return "%.10g" % v
    return u"%s" % (v,)


def _aplatir(prefixe, valeurs, sortie):
    for nom, v in valeurs.items():
        if nom == "id":  # numéro interne d'IfcOpenShell
            continue
        cle = prefixe + "." + nom
        if isinstance(v, dict):
            _aplatir(cle, v.get("properties", v), sortie)
        else:
            t = _texte(v)
            if t:
                sortie[cle] = t


def proprietes(element):
    """{"Pset.Propriété": texte}, celles du type comprises. Valeurs laissées dans les unités du fichier."""
    sortie = {}
    for pset, valeurs in charger().util.element.get_psets(element).items():
        _aplatir(pset, valeurs, sortie)
    return sortie


def etage(element):
    c = charger().util.element.get_container(element, ifc_class="IfcBuildingStorey")
    if c is None:
        return SANS_ETAGE
    return c.Name or getattr(c, "LongName", None) or SANS_ETAGE


def nom_type(element):
    t = charger().util.element.get_type(element)
    if t is not None and t != element and getattr(t, "Name", None):
        return t.Name
    return getattr(element, "ObjectType", None) or ""


def _couleur(geometrie, sommets, faces):
    """Couleur (r, v, b) 0-255 de la matière qui couvre le plus de surface, ou None sans matière."""
    import numpy as np
    matieres = geometrie.materials
    if not len(matieres):
        return None
    ids = np.array(geometrie.material_ids, dtype=int)
    a, b, c = (sommets[faces[:, i]] for i in range(3))
    aires = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    ok = ids >= 0
    if not ok.any():
        return None
    m = matieres[int(np.bincount(ids[ok], weights=aires[ok]).argmax())]
    d = m.diffuse
    if not m.instance_id() or d is None:  # 0 : couleur inventée par IfcOpenShell faute de matière
        return None
    rvb = (d.r(), d.g(), d.b()) if hasattr(d, "r") else tuple(d)[:3]
    if any(x != x for x in rvb):  # couleur absente : NaN
        return None
    return tuple(int(round(255 * min(1.0, max(0.0, x)))) for x in rvb)


def elements(fichier, produits, fils=None):
    """Produit après produit : dict guid, nom, classe, etage, type, couleur, sommets (mètres, repère
    du projet), faces (triangles), proprietes, avancement (0-100). Les baies sont déjà percées."""
    if not produits:
        return
    ios = charger()
    reglages = ios.geom.settings()
    reglages.set("use-world-coords", True)
    it = ios.geom.iterator(reglages, fichier, fils or max(1, (os.cpu_count() or 2) - 1), include=produits)
    if not it.initialize():
        return
    while True:
        forme = it.get()
        g = forme.geometry
        sommets, faces = ios.util.shape.get_vertices(g), ios.util.shape.get_faces(g)
        if len(faces):
            e = fichier.by_guid(forme.guid)
            yield {"guid": e.GlobalId, "nom": e.Name or e.is_a(), "classe": e.is_a(), "etage": etage(e),
                   "type": nom_type(e), "couleur": _couleur(g, sommets, faces), "sommets": sommets,
                   "faces": faces, "proprietes": proprietes(e), "avancement": it.progress()}
        if not it.next():
            break


def textes(element):
    """Texte utilisateur de l'objet Rhino, dans l'ordre."""
    t = [("GlobalId", element["guid"]), ("Classe", element["classe"]), ("Étage", element["etage"])]
    if element["type"]:
        t.append(("Type", element["type"]))
    return t + sorted(element["proprietes"].items())


def chemin_calque(element, racine, par_etage=False):
    """Noms des calques emboîtés : racine, (étage), classe."""
    noms = [racine] + ([element["etage"]] if par_etage else []) + [element["classe"]]
    return tuple(n.replace("::", " - ").strip() or "-" for n in noms)
