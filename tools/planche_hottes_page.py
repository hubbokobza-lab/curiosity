# -*- coding: utf-8 -*-
"""Met en page les images de planche_hottes.py (Mac : qlmanage et ffmpeg).

    python3 -B tools/planche_hottes_page.py DOSSIER_IMAGES SORTIE.png"""
import base64
import os
import subprocess
import sys
import tempfile

# clé, titre, cotes, où, ce qu'il faut savoir
MUR = [
    ("voile", "1  Voile d'enduit", "L 130 · P 52 · 27 au plafond", "Mur", "Maçonnée : le plafond descend en une seule courbe."),
    ("demi_colonne", "2  Demi-colonne cannelée", "L 96 · P 50 · jusqu'au plafond", "Mur", "Cannelures de 4 cm, teinte au choix."),
    ("coffre", "3  Coffre plein", "L du linéaire · P 40", "Mur", "Fil du bois continu, l'aspiration est une fente dessous."),
    ("feuille", "4  Feuille pliée", "L 90 · P 54 · tôle de 8 mm", "Mur", "Une tôle décollée du mur ; le moteur est caché derrière."),
    ("tablette", "5  Tablette aspirante", "L du linéaire · P 40 · H 11", "Mur", "Matière du plan. Moteur à loger dans le mur ou à distance."),
]
ILOT = [
    ("coupole", "6  Coupole", "Ø 96 · H 41 · conduit Ø 12", "Îlot", "Laiton brossé ici, laque possible."),
    ("disque", "7  Galet", "Ø 110 · H 12", "Îlot", "Trois câbles, sans conduit : air filtré et rendu à la pièce."),
    ("barre", "8  Barre", "L 200 · P 24 · H 14", "Îlot", "Éclaire tout l'îlot. Sans conduit, comme le galet."),
    ("plafond", "9  Ciel", "L 220 · P 105 · H 20", "Îlot, au plafond", "Caisson d'enduit, liseré de lumière. À 1,46 m du plan."),
    ("plan", "10  Dans le plan", "Fente de 11 × 45", "Îlot ou mur", "Rien au-dessus ; le moteur prend place dans le meuble."),
]
W, H, G, M, T = 780, 520, 40, 70, 128


def main():
    dossier, sortie = sys.argv[1], sys.argv[2]
    e, tmp = [], tempfile.mkdtemp()

    def texte(x, y, s, t, coul="#222", gras=400):
        e.append('<text x="%g" y="%g" font-family="Helvetica Neue, Helvetica, Arial" font-size="%g" fill="%s" font-weight="%d">%s</text>'
                 % (x, y, t, coul, gras, s.replace("&", "&amp;")))

    def image(cle, x, y):
        petite = os.path.join(tmp, cle + ".jpg")          # à la taille de la page : au-delà, qlmanage se bloque
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(dossier, "hotte_%s.png" % cle), "-vf", "scale=%d:-1:flags=lanczos" % W,
                               "-q:v", "2", petite])
        with open(petite, "rb") as f:
            e.append('<image x="%g" y="%g" width="%d" height="%d" xlink:href="data:image/jpeg;base64,%s"/>' % (x, y, W, H, base64.b64encode(f.read()).decode()))

    texte(M, 92, "Hottes de cuisine : dix propositions", 46, gras=500)
    texte(M, 134, "Cotes en centimètres. Pièce de 2,60 m sous plafond, même point de vue par série.", 23, "#666")
    y = 190
    for titre, serie, extra in (("Contre un mur", MUR, None), ("Au-dessus d'un îlot", ILOT, "plan_pres")):
        texte(M, y + 26, titre, 28, "#222", 500)
        y += 52
        for i in range(6):
            cx, cy = M + (i % 3) * (W + G), y + (i // 3) * (H + T)
            if i < 5:
                cle, nom, cotes, ou, mot = serie[i]
                image(cle, cx, cy)
                texte(cx, cy + H + 36, nom, 27, gras=500)
                texte(cx, cy + H + 66, "%s — %s" % (ou, cotes), 21, "#444")
                texte(cx, cy + H + 94, mot, 21, "#777")
            elif extra:
                image(extra, cx, cy)
                texte(cx, cy + H + 36, "10  Dans le plan, de près", 27, gras=500)
            else:
                e.append('<rect x="%g" y="%g" width="%d" height="%d" fill="#f4f2ee"/>' % (cx, cy, W, H))
                for k, (s, g) in enumerate((
                        ("Hauteur au-dessus de la plaque", 500), ("65 cm sur toutes les images, sauf 9 et 10. Réglable.", 400),
                        ("C'est l'usage des notices de fabricants (65 cm au gaz,", 400), ("55 à 70 en induction), pas une règle : la notice de", 400),
                        ("l'appareil choisi fait foi.", 400), ("", 400), ("Écartées", 500), ("Cylindre suspendu et lame inclinée en verre noir :", 400),
                        ("trop vus.", 400), ("", 400), ("Dessins de forme, pas des appareils : débit, moteur", 400), ("et évacuation restent à étudier.", 400))):
                    texte(cx + 44, cy + 62 + 36 * k, s, 24, "#222" if g == 500 else "#555", g)
        y += 2 * (H + T) + 14
    larg, haut = 2 * M + 3 * W + 2 * G, y + 10
    c = max(larg, haut)
    svg = os.path.join(tmp, "p.svg")
    with open(svg, "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="%d" height="%d" viewBox="0 0 %d %d">'
                '<rect width="100%%" height="100%%" fill="white"/>%s</svg>' % (c, c, c, c, "".join(e)))
    subprocess.run(["qlmanage", "-t", "-s", str(c), "-o", tmp, svg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    return subprocess.call(["ffmpeg", "-v", "error", "-y", "-i", svg + ".png", "-vf", "crop=iw*%f:ih*%f:0:0" % (larg / float(c), haut / float(c)),
                            "-frames:v", "1", "-update", "1", sortie])


if __name__ == "__main__":
    sys.exit(main())
