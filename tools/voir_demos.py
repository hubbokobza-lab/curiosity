# -*- coding: utf-8 -*-
"""Démonstrations de la palette, vues sans Rhino : la vraie palette et la vraie carte (plugin/Palette*.cs), avec Eto, sur Mac.

    python3 -B tools/voir_demos.py images garde-corps DOSSIER    chaque image du mouvement, puis un GIF et un MP4 par thème (ffmpeg)
    python3 -B tools/voir_demos.py planche rhino/palette/demos DOSSIER    toutes les démonstrations d'un dossier, six instants chacune
    python3 -B tools/voir_demos.py places                        placement de la carte : 100 000 cas au hasard
    python3 -B tools/voir_demos.py carte garde-corps DOSSIER     la carte à l'écran, sept secondes ; capture dans DOSSIER
                                                                 (attend que la souris soit immobile trois secondes ; ne pas la bouger pendant l'essai)
                                                                 code 1 : défaut ; code 2 : essai dérangé (souris, autre application), à refaire

Il faut Rhino 9 (ses bibliothèques sont lues sur place, il n'est ni ouvert ni touché) et ~/.dotnet. L'Eto employé est celui de NuGet
(2.8.3), pas celui de Rhino : le comportement de la fenêtre dans Rhino reste à voir dans Rhino."""
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino as H

SORTIE = os.path.join(H.RACINE, "cache", "hors_rhino_palette")


def construire():
    o = SORTIE + "/obj/"
    r = subprocess.run([H.DOTNET, "build", os.path.join(ICI, "hors_rhino_palette"), "-c", "Release", "-v", "q", "-o", SORTIE + "/bin",
                        "-p:BaseIntermediateOutputPath=" + o, "-p:MSBuildProjectExtensionsPath=" + o], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(r.stdout.decode("utf-8", "replace"))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    construire()
    if len(sys.argv) > 3:
        os.makedirs(sys.argv[3], exist_ok=True)
    env = dict(os.environ, CURIOSITY_RHINO_DLL=H.DLL, CURIOSITY_CODE=H.RACINE, DOTNET_ROLL_FORWARD="LatestMajor")
    commande = [H.NET, SORTIE + "/bin/hors_rhino_palette.dll"] + sys.argv[1:]
    p = subprocess.Popen(commande, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for l in p.stdout:
        l = l.decode("utf-8", "replace").rstrip()
        print(l, flush=True)
        if l.startswith("REGION "):
            time.sleep(2.6)
            subprocess.call(["screencapture", "-x", "-R" + l[7:], os.path.join(sys.argv[3], "carte.png")])
    if p.wait() == 0 and sys.argv[1] == "images":
        for theme in ("clair", "sombre"):
            base = os.path.join(sys.argv[3], theme)
            entree = ["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", base + "-%03d.png"]
            nom = os.path.join(sys.argv[3], "%s-%s" % (sys.argv[2], theme))
            subprocess.check_call(entree + ["-vf", "fps=25,split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=none", nom + ".gif"])
            subprocess.check_call(entree + ["-pix_fmt", "yuv420p", "-crf", "16", "-movflags", "+faststart", nom + ".mp4"])
    sys.exit(p.returncode)


if __name__ == "__main__":
    main()
