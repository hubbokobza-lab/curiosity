# -*- coding: utf-8 -*-
"""Calculs confiés au plugin (plugin/Calcul.cs, plugin/Tissu.cs), et travail partagé entre les cœurs du poste.

    moteur("Calcul", 1)        un objet C# du plugin, ou None : pas de plugin, plugin d'une autre version. L'appelant garde alors sa
                               version Python, qui donne les mêmes nombres (tools/test_natif.py), en plus lent.
    reels(L), entiers(L)       listes -> tableaux .NET ;  liste(T)  l'inverse, d'un bloc
    chacun(f, L)               [f(x) pour x dans L], plusieurs à la fois : pour les appels longs à Rhino, qui se font hors de Python

CURIOSITY_SANS_NATIF=1, ou ACTIF = False : tout en Python. Marche hors de Rhino (tout rend None)."""
from __future__ import division, print_function, absolute_import
import os
import threading
try:
    import System
except ImportError:
    System = None

ACTIF = not os.environ.get("CURIOSITY_SANS_NATIF")
_types = {}


def moteur(nom, version):
    if System is None or not ACTIF:
        return None
    if nom not in _types:
        _types[nom] = None
        try:
            for a in System.AppDomain.CurrentDomain.GetAssemblies():
                if a.GetName().Name == "Curiosity":
                    t = a.GetType("Curiosity." + nom)
                    if t is not None:
                        _types[nom] = t                 # plusieurs fois chargé (essais) : le dernier
        except Exception:                               # System de remplacement (essais hors de Rhino)
            pass
    if _types[nom] is None:
        return None
    try:
        o = System.Activator.CreateInstance(_types[nom])
        return o if getattr(o, "Version", version) == version else None
    except Exception:
        return None


def reels(L):
    return System.Array[System.Double](L if isinstance(L, list) else list(L))


def entiers(L):
    return System.Array[System.Int32](L if isinstance(L, list) else list(L))


def liste(T):
    try:
        return memoryview(T).tolist()      # Python 3 : dix fois plus rapide qu'élément par élément
    except TypeError:
        return list(T)


def chacun(f, L, fils=8):
    """L'ordre est gardé ; la première erreur (dans l'ordre de L) est relancée une fois tout fini."""
    L = list(L)
    n = min(fils, len(L), max(1, System.Environment.ProcessorCount - 1) if System is not None else 1)
    if n < 2:
        return [f(x) for x in L]
    out, erreurs, suivant, verrou = [None] * len(L), {}, [0], threading.Lock()

    def travail():
        while True:
            with verrou:
                i = suivant[0]
                suivant[0] += 1
            if i >= len(L):
                return
            try:
                out[i] = f(L[i])
            except Exception as ex:
                erreurs[i] = ex
    T = [threading.Thread(target=travail) for _k in range(n)]
    for t in T:
        t.start()
    for t in T:
        t.join()
    if erreurs:
        raise erreurs[min(erreurs)]
    return out
