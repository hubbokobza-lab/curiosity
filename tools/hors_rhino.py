# -*- coding: utf-8 -*-
"""Lance un script du projet hors de Rhino, avec le vrai RhinoCommon et IronPython (le moteur de Rhino 7).

    python3 -B tools/hors_rhino.py mon_script.py [arguments]

Rhino 9 doit être installé (Mac), mais n'est ni ouvert ni touché ; ses bibliothèques sont lues sur place. Il faut aussi
~/.dotnet (celui qui compile le plugin). Marche : géométrie, maillages, SubD, blocs, document sans fenêtre, lecture de .3dm.
Ne marche pas : fenêtres, booléens, balayages (Rhino s'arrête net), et le mailleur de Brep, dont les réglages sont ignorés : le maillage de rendu d'un
solide ne se juge que dans Rhino. Usage non documenté par McNeel : pour nos essais seulement."""
from __future__ import print_function
import glob
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
APP = os.environ.get("CURIOSITY_RHINO_APP") or "/Applications/Rhino 9.app"
CADRES = APP + "/Contents/Frameworks"
DLL = CADRES + "/RhCore.framework/Versions/A/Resources"
NET = DLL + "/dotnet/arm64/dotnet"                       # le .NET livré avec Rhino 9, celui que ses bibliothèques attendent
DOTNET = os.path.expanduser("~/.dotnet/dotnet")
SORTIE = os.path.join(RACINE, "cache", "hors_rhino")


def manque():
    """Ce qui manque sur ce poste, ou None."""
    for f, nom in ((DLL + "/RhinoCommon.dll", "Rhino 9 (Mac)"), (DOTNET, "~/.dotnet/dotnet"), (bibliotheque(), "la bibliothèque Python 2.7 de Rhino")):
        if not f or not os.path.exists(f):
            return nom
    return None


def bibliotheque():
    return next((d for d in sorted(glob.glob(os.path.expanduser("~/.rhinocode/py27-rh*/Lib")), reverse=True)), None)


def construire():
    """Compile le lanceur s'il n'est pas à jour."""
    source = os.path.join(ICI, "hors_rhino")
    dll = os.path.join(SORTIE, "bin", "hors_rhino.dll")
    # les bancs (.py) sont lus à l'exécution : les modifier ne périme pas le lanceur
    fichiers = [os.path.join(source, f) for f in os.listdir(source) if f.endswith((".cs", ".csproj"))]
    if os.path.exists(dll) and os.path.getmtime(dll) > max(os.path.getmtime(f) for f in fichiers):
        return dll
    r = subprocess.run([DOTNET, "build", source, "-c", "Release", "-v", "q", "-o", os.path.join(SORTIE, "bin"), "-p:RhinoApp=" + DLL,
                        "-p:BaseIntermediateOutputPath=" + os.path.join(SORTIE, "obj") + "/", "-p:MSBuildProjectExtensionsPath=" + os.path.join(SORTIE, "obj") + "/"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(r.stdout.decode("utf-8", "replace"))
    return dll


def indexer(donnees, code=RACINE):
    """Index des pièces d'Archicad refait dans une copie des données : il note des chemins absolus. Sans cela, chaque banc
    reparcourt 4000 dossiers. Dans un autre Python : le code testé ne se mélange pas à celui de l'appelant."""
    subprocess.check_call([sys.executable, "-B", "-c", """
import os, sys
sys.path[:0] = [sys.argv[1], os.path.join(sys.argv[1], "rhino")]      # la racine d'abord : rhino/gdl.py masquerait le paquet gdl
import gdl_sync
from gdl.library import Library
v = gdl_sync.installe()
if v:
    f = os.path.join(v, "index.json")
    if os.path.exists(f):
        os.remove(f)
    Library(gdl_sync.racines(v), cache_file=f)
""", code], env=dict(os.environ, CURIOSITY_DATA=donnees))


def lancer(script, *arguments, **options):
    """Lance le script ; rend le subprocess.CompletedProcess."""
    env = dict(os.environ, CURIOSITY_RHINO_DLL=DLL, CURIOSITY_RHINO_NATIF=CADRES + "/RhCommon.framework/Versions/A/RhCommon",
               CURIOSITY_PYLIB=bibliotheque(), CURIOSITY_RS=os.path.join(os.path.dirname(bibliotheque()), "site-rhinopython"), DYLD_FRAMEWORK_PATH=CADRES, DYLD_FALLBACK_LIBRARY_PATH=CADRES,
               CURIOSITY_SDK=os.path.dirname(sorted(glob.glob(os.path.expanduser("~/.dotnet/sdk/*/System.CodeDom.dll")))[-1]),
               DOTNET_ROLL_FORWARD="LatestMajor", DOTNET_ROOT=os.path.dirname(NET), DOTNET_DbgEnableMiniDump="0",
               DOTNET_SYSTEM_IO_DISABLEFILELOCKING="1",      # sur un partage réseau, deux essais ne pourraient pas lire le même script
               DYLD_INSERT_LIBRARIES=CADRES + "/libOpenImageIO_UtilRH.dylib")
    return subprocess.run([NET if os.path.exists(NET) else DOTNET, construire(), os.path.abspath(script)] + [str(a) for a in arguments], env=env, **options)


if __name__ == "__main__":
    if manque():
        sys.exit("Introuvable sur ce poste : " + manque())
    sys.exit(lancer(*sys.argv[1:]).returncode)
