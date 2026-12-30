# -*- coding: utf-8 -*-
"""Dessine les placages de menuiserie (rhino/textures_mobilier/placage_*.jpg), sans image extérieure.

Une image couvre 2 m sur 2 m et se répète sans raccord ; le fil est vertical. À l'échelle réelle : feuilles de 16 à 25 cm
posées côte à côte, veines de 2 à 8 mm presque droites (dosse à longues flammes étirées sur le coeur de la feuille, fil serré vers ses bords), pores
fins de quelques millimètres. Usage : python3 tools/textures_placage.py [dossier]   (numpy et ffmpeg)
"""
import os
import subprocess
import sys
import numpy as np

N = 2048           # points pour 2 m : un point par millimètre
ICI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino", "textures_mobilier")
FEUILLES = (210, 190, 245, 170, 225, 205, 180, 235, 188, 200)      # largeurs en points, 2048 en tout


def bruit(alea, su, sv):
    """Bruit périodique, lissé sur su points en travers du fil et sv points le long ; écart type 1."""
    f = np.fft.fftfreq(N)
    filtre = np.exp(-2 * np.pi ** 2 * ((f[None, :] * su) ** 2 + (f[:, None] * sv) ** 2))
    b = np.real(np.fft.ifft2(np.fft.fft2(alea.randn(N, N)) * filtre))
    return (b - b.mean()) / b.std()


def placage(nom, graine, clair, fonce, force, pores, dossier):
    alea = np.random.RandomState(graine)
    w = np.arange(N)[:, None] / float(N)
    v = np.zeros((N, N))
    derive = bruit(alea, 90, 420)
    x0 = 0
    for k, l in enumerate(FEUILLES):
        x = (np.arange(l) + 0.5) / l * 2 - 1.0                        # -1 à 1 d'un bord à l'autre de la feuille
        coeur = alea.uniform(-0.35, 0.35)
        d = np.abs(x - coeur)[None, :]
        # cernes coupés presque à plat : espacés au coeur, serrés vers les bords ; ils montent lentement le long du fil
        phase = 9.0 * d + 13.0 * d ** 2 + (1 if k % 2 else -1) * 2.0 * w + 0.30 * derive[:, x0:x0 + l] + alea.uniform(0, 1)
        t = phase - np.floor(phase)
        cerne = np.where(t < 0.80, (t / 0.80) ** 2.0, 1 - (t - 0.80) / 0.20)
        v[:, x0:x0 + l] = 0.42 + force * (cerne - 0.4) * (0.6 + 0.4 * np.clip(d, 0, 1)) + alea.uniform(-0.05, 0.05)
        x0 += l
    v += 0.055 * bruit(alea, 1.0, 160) + 0.06 * bruit(alea, 4, 500) + 0.05 * bruit(alea, 60, 700)
    v += pores * np.clip(bruit(alea, 0.6, 7) - 1.7, 0, 1.2)
    v = np.clip(v, 0, 1)[..., None]
    img = np.array(clair) * (1 - v) + np.array(fonce) * v
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (N, N), "-i", "-",
                    "-q:v", "6", os.path.join(dossier, nom)], input=np.clip(img, 0, 255).astype(np.uint8).tobytes(), check=True)
    return [int(round(c)) for c in img.reshape(-1, 3).mean(0)]


if __name__ == "__main__":
    ou = sys.argv[1] if len(sys.argv) > 1 else ICI
    assert sum(FEUILLES) == N
    for a in (("placage_noyer.jpg", 11, (140, 101, 72), (74, 48, 34), 0.34, 0.20),
              ("placage_chene.jpg", 23, (190, 152, 108), (142, 105, 68), 0.24, 0.24),
              ("placage_chene_clair.jpg", 37, (221, 193, 153), (184, 151, 109), 0.22, 0.20)):
        print(a[0], placage(*(a + (ou,))))
