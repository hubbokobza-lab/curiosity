# -*- coding: utf-8 -*-
"""Dessine les textures du mobilier autres que le bois (tissus, cuirs, cannage, pierre, métaux brossés).

Même principe que tools/textures_bois.py : aucune image extérieure, images répétables sans raccord.
La taille réelle couverte par chaque image est donnée dans rhino/gdl_matieres.py (table IMAGES_MATIERES).
Usage : python3 tools/textures_matieres.py   (numpy et ffmpeg)
"""
import os
import subprocess
import numpy as np
from textures_bois import ICI


def ecrire(nom, valeur, clair, fonce, qualite=4):
    n = valeur.shape[0]
    v = np.clip(valeur, 0, 1)[..., None]
    img = np.array(clair, float) * (1 - v) + np.array(fonce, float) * v
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (n, n),
                    "-i", "-", "-q:v", str(qualite), os.path.join(ICI, nom)],
                   input=np.clip(img, 0, 255).astype(np.uint8).tobytes(), check=True)


def bruit(n, graine, su, sv):
    """Bruit périodique lissé sur su points en largeur et sv en hauteur ; écart type 1."""
    b = np.random.RandomState(graine).randn(n, n)
    f = np.fft.fftfreq(n)
    b = np.real(np.fft.ifft2(np.fft.fft2(b) * np.exp(-2 * np.pi ** 2 * ((f[None, :] * su) ** 2 + (f[:, None] * sv) ** 2))))
    return (b - b.mean()) / b.std()


def toile(nom, graine, clair, fonce, chine, n=1024, pas=4):
    """Armure toile : fils de chaîne et de trame croisés, chinés et irréguliers."""
    y, x = np.mgrid[0:n, 0:n]
    i, j = x // pas, y // pas
    k = n // pas
    al = np.random.RandomState(graine)
    chaine = bruit(n, graine + 1, 0.8, 26) * 0.7 + al.randn(k)[i] * 0.6
    trame = bruit(n, graine + 2, 26, 0.8) * 0.7 + al.randn(k)[j] * 0.6
    dessus = (i + j) % 2 == 0
    creux = np.where(dessus, np.abs((x % pas + 0.5) / pas - 0.5), np.abs((y % pas + 0.5) / pas - 0.5)) * 2
    v = 0.42 + chine * np.where(dessus, chaine, trame) + 0.16 * (creux - 0.5) + 0.05 * bruit(n, graine + 3, 40, 40)
    ecrire(nom, v, clair, fonce, 5)


def bouclette(nom, graine, clair, fonce, n=1024):
    """Boucles serrées : petits bourrelets clairs séparés par des creux."""
    b = np.abs(bruit(n, graine, 3.2, 3.2)) + 0.6 * np.abs(bruit(n, graine + 1, 1.8, 1.8))
    ecrire(nom, 0.85 - 0.55 * np.clip(b, 0, 1.6) / 1.6 - 0.25 * np.clip(b, 0, 0.5) + 0.05 * bruit(n, graine + 2, 60, 60),
           clair, fonce, 5)


def feutre(nom, graine, clair, fonce, n=512):
    ecrire(nom, 0.45 + 0.13 * bruit(n, graine, 0.7, 5) + 0.13 * bruit(n, graine + 1, 5, 0.7) + 0.10 * bruit(n, graine + 2, 22, 22),
           clair, fonce)


def velours(nom, graine, clair, fonce, n=512):
    """Poil ras : larges moirures couchées, grain très fin."""
    ecrire(nom, 0.48 + 0.045 * bruit(n, graine, 60, 50) + 0.03 * bruit(n, graine + 2, 0.6, 1.4),
           clair, fonce)


def velours_fronces(nom, graine, clair, fonce, n=1024):
    """Un coussin entier, de couture à couture : moirures, et fronces courtes perpendiculaires aux coutures."""
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n
    v = 0.48 + 0.045 * bruit(n, graine, 120, 100) + 0.03 * bruit(n, graine + 2, 1.2, 2.8)
    for i, (d, le_long) in enumerate(((x, False), (1 - x, False), (y, True), (1 - y, True))):
        plis = bruit(n, graine + 10 + i, 5, 60) if le_long else bruit(n, graine + 10 + i, 60, 5)
        portee = 0.055 * np.clip(1 + 0.45 * (bruit(n, graine + 20 + i, 26, 400) if le_long else bruit(n, graine + 20 + i, 400, 26)), 0.3, 2)
        v = v + 0.045 * plis * np.exp(-(d / portee) ** 1.3) + 0.10 * np.exp(-d / 0.012)
    ecrire(nom, v, clair, fonce)


def cellules(n, graine, k):
    """Distances aux deux germes les plus proches, k x k germes répartis sans raccord."""
    al = np.random.RandomState(graine)
    gx, gy = al.rand(k, k), al.rand(k, k)
    y, x = np.mgrid[0:n, 0:n] / (n / float(k))
    ci, cj = np.floor(x).astype(int), np.floor(y).astype(int)
    d1 = np.full((n, n), 9.0)
    d2 = d1.copy()
    for a in range(-2, 3):
        for b in range(-2, 3):
            i, j = ci + a, cj + b
            d = np.hypot(i + gx[j % k, i % k] - x, j + gy[j % k, i % k] - y)
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    return d1, d2


def cuir(nom, graine, clair, fonce, patine, n=1024, k=150):
    """Grain du cuir : petites cellules bombées, sillons fins, patine large."""
    d1, d2 = cellules(n, graine, k)
    sillon = np.clip(1 - (d2 - d1) / 0.28, 0, 1)
    ecrire(nom, 0.30 + 0.38 * sillon + patine * bruit(n, graine + 1, 70, 70) + 0.5 * patine * bruit(n, graine + 2, 14, 14),
           clair, fonce, 5)


def corde(nom, graine, clair, fonce, n=768, brins=56):
    """Une assise entière : corde parallèle aux quatre bords, qui se croise sur les diagonales."""
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    cote = np.abs(x) > np.abs(y)
    d = np.where(cote, np.abs(x), np.abs(y))         # distance au centre : les brins suivent le bord
    b = d * brins / 2.0
    al = np.random.RandomState(graine).randn(4, brins)
    pan = np.where(cote, np.where(x > 0, 0, 1), np.where(y > 0, 2, 3))
    v = 0.30 + 0.42 * np.abs(b % 1.0 * 2 - 1) ** 3 + 0.06 * al[pan, np.floor(b).astype(int) % brins]
    le_long = np.where(cote, y, x)
    v = v + 0.05 * np.sin(2 * np.pi * (le_long * 90 + b * 0.5)) + 0.04 * bruit(n, graine + 1, 2, 2)
    v = v + 0.22 * np.exp(-(np.abs(np.abs(x) - np.abs(y)) / 0.012) ** 2)
    ecrire(nom, v, clair, fonce, 5)


def cannage(nom, graine, clair, fonce, n=512, mailles=8):
    """Cannage à trous octogonaux : brins doubles dans les deux sens, brins en biais aux angles."""
    y, x = np.mgrid[0:n, 0:n] * mailles / float(n)
    v = np.full((n, n), 1.0)

    def brin(coord, centre, demi, ton):
        d = np.abs((coord - centre + 0.5) % 1.0 - 0.5)
        return d < demi, ton + 0.22 * (d / demi) ** 2
    coin = np.abs((x + 0.5) % 1.0 - 0.5) + np.abs((y + 0.5) % 1.0 - 0.5)      # brins en biais : ils coupent les angles des trous
    v = np.where(np.abs(coin - 0.66) < 0.075, 0.24 + 0.22 * ((coin - 0.66) / 0.075) ** 2, v)
    for c, centre, demi, ton in ((x, 0.42, 0.055, 0.12), (x, 0.58, 0.055, 0.12), (y, 0.42, 0.055, 0.05), (y, 0.58, 0.055, 0.05)):
        ici, t = brin(c, centre, demi, ton)
        v = np.where(ici, t, v)
    ecrire(nom, np.where(v < 0.99, v + 0.05 * bruit(n, graine, 2, 2), v), clair, fonce, 3)


def travertin(nom, graine, clair, fonce, n=1024):
    """Lits horizontaux ondulés, cavités allongées."""
    lits = bruit(n, graine, 190, 9) * 0.55 + bruit(n, graine + 1, 90, 3.0) * 0.30 + bruit(n, graine + 2, 60, 40) * 0.35
    trous = np.clip((bruit(n, graine + 3, 7, 2.2) + 0.5 * bruit(n, graine + 4, 150, 14) - 2.35) * 1.8, 0, 1)
    ecrire(nom, 0.30 + 0.16 * lits + 0.03 * bruit(n, graine + 5, 0.8, 0.8) + 0.55 * trous, clair, fonce)


def marbre(nom, graine, clair, fonce, force, n=1024):
    """Fond laiteux et veines fines : lignes de niveau d'un bruit étiré, plus ou moins marquées selon l'endroit."""
    a, b = bruit(n, graine, 70, 120), bruit(n, graine + 1, 120, 60)
    grain = 0.10 * bruit(n, graine + 2, 9, 14)
    veines = np.exp(-np.abs(a + grain) / 0.035) * np.clip(0.55 + 0.5 * b, 0, 1)
    fines = np.exp(-np.abs(b - 0.4 + 1.5 * grain) / 0.02) * np.clip(0.3 + 0.4 * a, 0, 1)
    ecrire(nom, 0.16 + 0.07 * bruit(n, graine + 3, 90, 90) + force * (0.75 * veines + 0.5 * fines), clair, fonce)


def tressage(nom, graine, clair, fonce, n=512, mailles=16):
    """Fil rond tressé serré, un dessus un dessous."""
    y, x = np.mgrid[0:n, 0:n]
    p = n // mailles
    i, j = x // p, y // (p // 2)
    u, w = (x % p + 0.5) / p, (y % (p // 2) + 0.5) / (p // 2)
    haut = (i + j) % 2 == 0
    v = 0.75 - 0.62 * np.sin(np.pi * w) ** 0.7 * np.where(haut, np.sin(np.pi * u) ** 0.4, 0.45)
    ecrire(nom, v + 0.05 * bruit(n, graine, 6, 1), clair, fonce)


def brosse(nom, graine, clair, fonce, n=512):
    ecrire(nom, 0.5 + 0.20 * bruit(n, graine, 0.6, 90) + 0.10 * bruit(n, graine + 1, 3, 160), clair, fonce)


if __name__ == "__main__":
    toile("tissu_gris.jpg", 101, (206, 206, 202), (134, 134, 131), 0.17)
    toile("tissu_laine.jpg", 111, (222, 218, 210), (160, 155, 147), 0.15)
    toile("tissu_lin.jpg", 211, (218, 208, 194), (162, 150, 134), 0.14)
    bouclette("tissu_bouclette.jpg", 121, (240, 235, 224), (176, 168, 152))
    feutre("feutre.jpg", 131, (244, 244, 239), (212, 212, 205))
    velours("velours.jpg", 201, (168, 118, 40), (100, 64, 16))
    velours_fronces("velours_fronces.jpg", 221, (168, 118, 40), (100, 64, 16))
    cuir("cuir_patine.jpg", 141, (172, 110, 66), (92, 52, 30), 0.13)
    cuir("cuir_noir.jpg", 151, (48, 48, 50), (16, 16, 17), 0.05)
    cuir("cuir_anthracite.jpg", 151, (84, 86, 87), (44, 46, 47), 0.04)
    toile("toile_ecrue.jpg", 231, (236, 228, 215), (204, 193, 177), 0.10)
    toile("toile_sable.jpg", 271, (213, 187, 140), (180, 153, 107), 0.08)
    corde("corde_tressee.jpg", 241, (226, 204, 168), (156, 130, 94))
    toile("laine_anthracite.jpg", 251, (94, 95, 98), (50, 50, 53), 0.12, 512)
    velours("velours_taupe.jpg", 261, (186, 172, 153), (92, 80, 66))
    cannage("cannage.jpg", 161, (222, 190, 134), (70, 50, 30))
    marbre("marbre_blanc.jpg", 411, (243, 241, 237), (128, 126, 126), 0.55)
    marbre("marbre_noir.jpg", 431, (38, 37, 40), (214, 208, 198), 0.60)
    tressage("tressage_resine.jpg", 451, (156, 142, 124), (58, 50, 42))
    brosse("rotin.jpg", 461, (212, 168, 114), (150, 106, 62))
    bouclette("peau_mouton.jpg", 471, (246, 238, 222), (206, 190, 162))
    travertin("travertin.jpg", 171, (234, 222, 202), (158, 134, 104))
    brosse("inox_brosse.jpg", 181, (196, 197, 195), (160, 161, 159))
    brosse("laiton_brosse.jpg", 191, (200, 158, 94), (166, 127, 68))
