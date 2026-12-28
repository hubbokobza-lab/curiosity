# -*- coding: utf-8 -*-
"""Dessine les textures de bois du mobilier (rhino/textures_mobilier), sans image extérieure.

Chaque image se répète sans raccord ; le fil du bois est vertical. Une image couvre 1 m en hauteur ;
en largeur 1 m, sauf le noyer ramageux (deux feuilles de placage en miroir, 29 lamelles).
Usage : python3 tools/textures_bois.py   (numpy et ffmpeg)
"""
import os
import subprocess
import numpy as np

N = 1024
ICI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino", "textures_mobilier")


def bruit(graine, su, sv):
    """Bruit périodique, lissé sur su points en travers du fil et sv points le long ; écart type 1."""
    b = np.random.RandomState(graine).randn(N, N)
    f = np.fft.fftfreq(N)
    filtre = np.exp(-2 * np.pi ** 2 * ((f[None, :] * su) ** 2 + (f[:, None] * sv) ** 2))
    b = np.real(np.fft.ifft2(np.fft.fft2(b) * filtre))
    return (b - b.mean()) / b.std()


def cernes(phase):
    """Cernes : montée lente du clair vers le foncé, retour rapide (bois d'été)."""
    t = phase - np.floor(phase)
    return np.where(t < 0.82, (t / 0.82) ** 2.2, 1 - (t - 0.82) / 0.18)


def ecrire(nom, valeur, clair, fonce):
    v = np.clip(valeur, 0, 1)[..., None]
    img = np.array(clair) * (1 - v) + np.array(fonce) * v
    brut = np.clip(img, 0, 255).astype(np.uint8).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (N, N),
                    "-i", "-", "-q:v", "3", os.path.join(ICI, nom)], input=brut, check=True)


def fil(nom, graine, rangs, clair, fonce, force):
    u = np.arange(N)[None, :] / float(N)
    phase = rangs * u + 0.9 * bruit(graine, 60, 260) + 0.10 * bruit(graine + 1, 9, 160)
    v = 0.30 + force * (cernes(phase) - 0.35) + 0.075 * bruit(graine + 2, 0.8, 45) + 0.06 * bruit(graine + 3, 45, 300)
    pores = np.clip(bruit(graine + 4, 0.6, 9) - 1.9, 0, 1)
    ecrire(nom, v + 0.22 * pores, clair, fonce)


def ramages(nom, graine, clair, fonce):
    u = np.arange(N)[None, :] / float(N)
    w = np.arange(N)[:, None] / float(N)
    x = np.abs((u * 2) % 1.0 - 0.5) * 2                     # 0 au coeur de la feuille, 1 à ses bords
    phase = -7 * w + 11 * x ** 2 + 0.55 * bruit(graine, 40, 90) + 0.07 * bruit(graine + 1, 7, 50)
    v = 0.30 + 0.55 * (cernes(phase) - 0.35) * (1 - 0.45 * x) + 0.07 * bruit(graine + 2, 0.8, 40) + 0.05 * bruit(graine + 3, 50, 250)
    joint = np.abs((u * 29 + 0.5) % 1.0 - 0.5) / 29 * N     # distance au joint des lamelles, en points
    ecrire(nom, v + 0.30 * np.clip(1.2 - joint, 0, 1), clair, fonce)


if __name__ == "__main__":
    fil("noyer_fil.jpg", 11, 34, (193, 155, 109), (112, 74, 44), 0.34)
    fil("chene_fil.jpg", 23, 64, (231, 193, 146), (174, 129, 82), 0.15)
    fil("chene_brut_fil.jpg", 29, 64, (200, 170, 130), (142, 112, 80), 0.15)
    fil("cerisier_fil.jpg", 51, 46, (220, 172, 121), (164, 112, 70), 0.18)
    fil("hetre_fil.jpg", 67, 60, (84, 53, 35), (50, 30, 19), 0.20)
    fil("noyer_fonce_fil.jpg", 83, 44, (114, 74, 48), (64, 39, 25), 0.26)
    fil("chene_dore_fil.jpg", 97, 52, (190, 146, 98), (128, 88, 52), 0.20)
    fil("bois_noirci_fil.jpg", 103, 56, (62, 48, 40), (30, 22, 18), 0.22)
    fil("teck_fil.jpg", 127, 50, (243, 211, 164), (203, 160, 112), 0.22)
    ramages("noyer_ramages.jpg", 37, (190, 148, 102), (98, 60, 36))
