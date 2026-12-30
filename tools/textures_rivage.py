# -*- coding: utf-8 -*-
"""Dessine le terrazzo de coquillages des appliques Rivage : une image par modèle, une pour la bague. Aucune photo recopiée.

Ce que montrent les photos des lampes (rond de 29 et oblong), et que ce script refait :
- liant minéral mat, beige rosé très clair, semé de points blancs et de bulles minuscules ;
- éclats de coquille blancs, plus ou moins enfouis dans le liant, donc plus ou moins francs, de 1 à 8 mm, souvent en lamelles ;
- éclats de moule anguleux, noir bleuté, gris ou bruns à bord noir, de 1 à 6 mm ; quelques-uns corail ou vert d'eau ;
- le dégradé part de l'ampoule : fragments serrés autour d'elle, rares loin d'elle. Éclats sombres relevés sur le rond de 29 : 8 à 9 % de
  la surface jusqu'à 85 mm du centre, 3 % à 110 mm, un peu plus dans le chanfrein ; sur l'oblong : 4 % près de la lampe, moins de
  0,5 % et des éclats plus petits au-delà de 115 mm ;
- la bague, contre le mur, est chargée partout de même.
Le modèle de 22 n'a pas été photographié : dégradé du rond de 29, ramené à son diamètre (zone dense de 18 cm sur les planches).

Les images sont à l'échelle, le centre de la lampe au point donné par rhino/gdl_mobilier_luminaires.py (IMAGE_RIVAGE).
Usage : python3 tools/textures_rivage.py [dossier]   (numpy et ffmpeg)
"""
import os
import subprocess
import sys
import numpy as np
from textures_bois import ICI

PX = 4.0                                        # points par millimètre
LIANT = np.array((231, 220, 212), float)
BLANCS = [(246, 244, 240), (240, 236, 229), (250, 249, 247), (226, 226, 226), (238, 228, 214)]
SOMBRES = [(40, 41, 48), (52, 52, 58), (34, 36, 44), (92, 92, 97), (120, 95, 74), (134, 108, 84), (78, 60, 50)]
RARES = [(202, 154, 124), (184, 184, 160), (190, 150, 140), (206, 186, 150)]


def pas_doux(a, b, x):
    t = np.clip((x - a) / float(b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Dalle(object):
    """Image de terrazzo de large x haut millimètres ; tour : le bord droit rejoint le bord gauche, le haut le bas."""

    def __init__(self, large, haut, graine, tour=False):
        self.l, self.h, self.tour = large, haut, tour
        self.w, self.n = int(round(large * PX)), int(round(haut * PX))
        self.al = np.random.RandomState(graine)
        self.img = np.empty((self.n, self.w, 3))
        self.img[:] = LIANT
        gros = self.al.randn(self.n, self.w)
        f0, f1 = np.fft.fftfreq(self.n)[:, None], np.fft.fftfreq(self.w)[None]
        for s, force in ((60, 0.8), (0.8, 1.1)):
            b = np.real(np.fft.ifft2(np.fft.fft2(gros) * np.exp(-2 * np.pi ** 2 * s * s * (f0 ** 2 + f1 ** 2))))
            self.img += (b / b.std() * force)[..., None]
        self.pris = np.zeros((self.n, self.w), bool)      # déjà couvert par un éclat franc

    def eclat(self, x, y, long_, mince, angle, couleur, force, bord=None, flou=0.12, seul=False):
        """Polygone anguleux de long_ x long_ * mince millimètres, centré en (x, y) millimètres."""
        n = self.al.randint(3, 7)
        t = np.sort((np.arange(n) + self.al.uniform(-0.32, 0.32, n)) * 2 * np.pi / n)
        q = self.al.uniform(0.75, 1.0, n)
        P = np.stack((np.cos(t) * q * long_ / 2, np.sin(t) * q * long_ * mince / 2), 1)
        c, s = np.cos(angle), np.sin(angle)
        P = P.dot(np.array(((c, s), (-s, c))))
        m = long_ / 2 + 0.5
        i0, i1 = int((y - m) * PX), int((y + m) * PX) + 1
        j0, j1 = int((x - m) * PX), int((x + m) * PX) + 1
        I, J = np.arange(i0, i1), np.arange(j0, j1)
        if self.tour:
            Ii, Jj = I % self.n, J % self.w
        else:
            I, J = I[(I >= 0) & (I < self.n)], J[(J >= 0) & (J < self.w)]
            if not len(I) or not len(J):
                return
            Ii, Jj = I, J
        X, Y = np.meshgrid((J + 0.5) / PX - x, (I + 0.5) / PX - y)
        d = np.full(X.shape, 1e9)                          # distance au bord, positive dedans
        for a, b in zip(P, np.roll(P, -1, 0)):
            u = b - a
            u = u / (np.hypot(*u) or 1.0)
            d = np.minimum(d, u[0] * (Y - a[1]) - u[1] * (X - a[0]))
        k = np.ix_(Ii, Jj)
        if seul and (self.pris[k] & (d > -0.3)).any():
            return
        a = np.clip(d / flou + 0.5, 0, 1) * force
        teinte = np.empty(X.shape + (3,))
        teinte[:] = couleur
        teinte += (self.al.uniform(-9, 9) + 7 * np.sin((X * np.cos(angle + 0.4) + Y * np.sin(angle + 0.4)) * self.al.uniform(2, 5)))[..., None]
        if bord is not None:                               # tranche noire de la moule, d'un seul côté
            cote = np.clip((X * np.cos(angle + 1.2) + Y * np.sin(angle + 1.2)) / (long_ * mince * 0.25) - 0.35, 0, 1)
            cote = np.maximum(cote, np.clip(1 - d / 0.22, 0, 1) * 0.6)[..., None]
            teinte = teinte * (1 - cote) + np.array(bord, float) * cote
        self.img[k] = self.img[k] * (1 - a[..., None]) + teinte * a[..., None]
        if seul:
            self.pris[k] |= d > 0

    def semer(self, densite, taille, blancs=0.30, sombres=0.021):
        """densite(x, y), de 0 à 1 et plus : part de la charge la plus forte ; taille(x, y) : facteur sur les éclats.
        blancs, sombres : éclats par millimètre carré à pleine charge."""
        al, S = self.al, self.l * self.h

        def points(n):
            n = al.poisson(n * S * 1.6)
            x, y = al.uniform(0, self.l, n), al.uniform(0, self.h, n)
            garde = al.uniform(0, 1.6, n) < densite(x, y)
            return zip(x[garde], y[garde], taille(x[garde], y[garde]))
        for x, y, k in points(blancs):                     # enfouis d'abord, francs ensuite
            mince = al.uniform(0.18, 0.4) if al.rand() < 0.4 else al.uniform(0.5, 0.95)
            self.eclat(x, y, k * min(9.0, 2.9 * np.exp(0.45 * al.randn())), mince, al.uniform(0, 6.3), BLANCS[al.randint(5)], al.uniform(0.2, 0.6), flou=0.5)
        for x, y, k in points(blancs * 0.45):
            mince = al.uniform(0.18, 0.4) if al.rand() < 0.45 else al.uniform(0.5, 0.95)
            self.eclat(x, y, k * min(7.5, 2.4 * np.exp(0.45 * al.randn())), mince, al.uniform(0, 6.3), BLANCS[al.randint(3)], al.uniform(0.75, 1.0))
        for x, y, k in points(blancs * 0.06):
            self.eclat(x, y, k * al.uniform(1.2, 3.0), al.uniform(0.3, 0.9), al.uniform(0, 6.3), RARES[al.randint(4)], al.uniform(0.5, 0.9))
        for x, y, k in points(blancs * 0.12):              # lamelles sombres enfouies, grises
            self.eclat(x, y, k * al.uniform(1.0, 3.2), al.uniform(0.12, 0.4), al.uniform(0, 6.3), (134, 130, 131), al.uniform(0.35, 0.75), flou=0.3)
        for x, y, k in points(sombres):
            i = al.randint(len(SOMBRES))
            mince = al.uniform(0.2, 0.4) if al.rand() < 0.5 else al.uniform(0.45, 0.8)
            force = al.uniform(0.9, 1.0) if k > 0.7 else al.uniform(0.35, 0.85)       # loin de la lampe : petits, souvent voilés
            self.eclat(x, y, k * min(8.0, 3.4 * np.exp(0.38 * al.randn())), mince, al.uniform(0, 6.3), SOMBRES[i], force, (30, 28, 30) if i > 3 else None, seul=True)

    def poudre(self, n=0.09):
        al = self.al
        for clair, k in (((250, 248, 245), n), ((176, 166, 158), n * 0.12)):
            for _i in range(int(k * self.l * self.h)):
                self.eclat(al.uniform(0.5, self.l - 0.5), al.uniform(0.5, self.h - 0.5), al.uniform(0.3, 0.6), 0.9, 0, clair, al.uniform(0.4, 0.9), flou=0.2)

    def ecrire(self, chemin):
        img = np.clip(self.img[::-1], 0, 255).astype(np.uint8)      # la première ligne du fichier est le haut
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (self.w, self.n), "-i", "-", "-q:v", "4", chemin],
                       input=img.tobytes(), check=True)


def rond(rayon, dense, rare, graine):
    """Plaque ronde ; dense : rayon où la charge commence à baisser ; rare : celui où elle est au plus bas."""
    c = rayon + 6.0
    d = Dalle(2 * c, 2 * c, graine)
    r = lambda x, y: np.hypot(x - c, y - c)
    d.semer(lambda x, y: 1 - 0.74 * pas_doux(dense, rare, r(x, y)) + 0.22 * pas_doux(rayon - 12, rayon - 7, r(x, y)), lambda x, y: np.ones(len(x)))
    d.poudre()
    return d


def oblong(rayon, entraxe, graine):
    c = rayon + 6.0
    d = Dalle(2 * c, 2 * c + entraxe, graine)
    r = lambda x, y: np.hypot(x - c, y - c - entraxe)       # la lampe est au centre du demi-cercle haut
    d.semer(lambda x, y: 1 - 0.80 * pas_doux(62, 122, r(x, y)), lambda x, y: 0.84 - 0.26 * pas_doux(62, 122, r(x, y)), blancs=0.26, sombres=0.018)
    d.poudre()
    return d


def bague():
    d = Dalle(2 * np.pi * 68, 120, 31, True)
    d.semer(lambda x, y: np.full(len(x), 0.6), lambda x, y: np.ones(len(x)))
    d.poudre()
    return d


if __name__ == "__main__":
    sortie = sys.argv[1] if len(sys.argv) > 1 else ICI
    for nom, d in (("29", lambda: rond(145, 84, 112, 29)), ("22", lambda: rond(110, 64, 92, 22)), ("20x50", lambda: oblong(100, 300, 50)), ("bague", bague)):
        d().ecrire(os.path.join(sortie, "rivage_%s.jpg" % nom))
