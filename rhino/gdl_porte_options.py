# -*- coding: utf-8 -*-
"""Réglages de la porte dans la fenêtre d'options commune : champs, plan du sens d'ouverture. Ce qu'on y voit : porte_habillage.py."""
from __future__ import division, print_function, absolute_import
import Eto.Drawing as ed
import Eto.Forms as ef
import gdl_core as core
import gdl_fenetre
import gdl_finitions as FI
import gdl_options
import gdl_teintes
import porte_habillage
import porte_plan as P


class Plan(ef.Drawable):
    """Le sens d'ouverture en plan, tel qu'on le voit debout devant la face. Il ne règle rien : il montre."""
    LARGE, HAUT = 440, 216

    def configurer(self, dlg):
        self.signaler, self.dessin, self.mots = None, [], []
        self.Size = ed.Size(self.LARGE, self.HAUT)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.actualiser(dlg.values)
        return self

    def valeur(self):
        return ""

    def definir(self, v):
        pass

    def actualiser(self, vals):
        self.dessin, self.mots = porte_habillage.plan(vals, float(self.LARGE), float(self.HAUT))
        self.Invalidate()

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        gdl_options.peindre(g, self.dessin)
        for x, y, t in self.mots:
            g.DrawText(ed.Fonts.Sans(9), gdl_fenetre.TRAIT, float(x), float(y), t)


def _sens():
    p = core.P("sens", u"Le sens, en plan", "widget", "", options=lambda dlg, p, v: Plan().configurer(dlg))
    p.pleine_ligne = True
    return p


def _matiere(nom, libelle):
    import gdl_porte as G
    codes = [q[0] for q in G.MATIERES[nom]]
    p = core.P(nom, libelle, "choice", P.DEFAUTS[nom], options=[(c, lab) for c, lab, _rgb in G.MATIERES[nom]])
    return gdl_teintes.marquer(p, lambda c: G.couleur_de(nom, c) if c in codes else None, (FI.LIBRE, G.TEINTES[nom]) if nom in G.TEINTES else None)


def _bloc(nom, libelle):
    return gdl_fenetre.choix_bloc(nom, libelle, [], None, u"Aucun", "")


def champs():
    import gdl_porte as G
    D, Q = P.DEFAUTS, core.P
    liste = lambda n, lab, L: Q(n, lab, "choice", D[n], options=L)
    general = [liste("type", u"Type", P.TYPES), liste("local", u"Règle à vérifier", [(c[0], c[1]) for c in porte_habillage.LOCAUX])]
    dimensions = [
        liste("taille", u"Largeur courante du vantail", [(t[0], u"%.0f x %.0f cm" % (100 * t[1], 100 * t[2])) for t in P.TAILLES] + [(P.LIBRE, u"Sur mesure")]),
        Q("vantail", u"Largeur du vantail", "length", D["vantail"], 0.35, 3.0),
        Q("h_vantail", u"Hauteur du vantail", "length", D["h_vantail"], 0.90, 6.0),
        Q("egaux", u"Deux vantaux égaux", "bool", D["egaux"]),
        Q("semi", u"Largeur du second vantail", "length", D["semi"], 0.20, 2.0),
        liste("forme", u"Haut de la porte", P.FORMES),
        liste("usage", u"Usage (change l'épaisseur, le bâti et le seuil)", P.USAGES),
        Q("imposte", u"Imposte, au-dessus", "length", D["imposte"], 0.0, 3.0),
        liste("lateral", u"Jour latéral, à côté", P.LATERAUX),
        Q("l_lateral", u"Largeur du jour latéral", "length", D["l_lateral"], 0.15, 2.0)]
    ouverture = [
        _sens(),
        liste("main", u"Côté des paumelles, ou côté où le vantail se range", P.MAINS),
        liste("mouvement", u"Pour l'ouvrir depuis la face", P.MOUVEMENTS),
        liste("rail", u"Côté du rail", P.RAILS),
        Q("angle", u"Ouverte à (degrés ; 0 : fermée)", "real", D["angle"], 0.0, 180.0),
        Q("ouvre2", u"Ouvrir aussi le second vantail", "bool", D["ouvre2"]),
        Q("course", u"Ouverte à (% ; 0 : fermée)", "real", D["course"], 0.0, 100.0),
        Q("plan2d", u"Dessiner le débattement au sol", "bool", D["plan2d"])]
    vantail = [
        liste("decor", u"Vantail", P.DECORS), _bloc("bloc_vantail", u"Bloc du vantail (mis à la taille)"),
        Q("rangs", u"Rangs, en hauteur", "int", D["rangs"], 1, 8), Q("colonnes", u"Colonnes, en largeur", "int", D["colonnes"], 1, 6),
        liste("repartition", u"Répartition des rangs", P.REPARTITIONS), Q("ep", u"Épaisseur du vantail", "length", D["ep"], 0.02, 0.10),
        liste("poignee", u"Poignée", P.POIGNEES), _bloc("bloc_poignee", u"Bloc de la poignée (taille gardée)"),
        Q("h_poignee", u"Hauteur de la poignée", "length", D["h_poignee"], 0.50, 1.60)]
    bati = [
        liste("chambranle", u"Chambranle (cache le joint du mur)", P.CHAMBRANLES),
        Q("ch_largeur", u"Largeur du chambranle", "length", D["ch_largeur"], 0.03, 0.30), Q("ch_saillie", u"Saillie du chambranle", "length", D["ch_saillie"], 0.005, 0.06),
        Q("bati", u"Largeur vue du bâti", "length", D["bati"], 0.03, 0.15), Q("profondeur", u"Profondeur du bâti (0 : au mieux)", "length", D["profondeur"], 0.0, 1.0),
        Q("feuillure", u"Feuillure (recouvrement du vantail)", "length", D["feuillure"], 0.008, 0.03),
        liste("place", u"Place dans l'épaisseur du mur", P.PLACES), Q("retrait", u"Retrait depuis la face", "length", D["retrait"], 0.0, 2.0),
        Q("ebrasement", u"Ébrasement (habille l'épaisseur du mur)", "bool", D["ebrasement"]),
        Q("jeu", u"Jeu autour du vantail", "length", D["jeu"], 0.001, 0.01), Q("jeu_bas", u"Jeu sous la porte", "length", D["jeu_bas"], 0.0, 0.05),
        Q("seuil", u"Seuil", "bool", D["seuil"]), Q("paumelles", u"Paumelles par vantail", "int", D["paumelles"], 2, 5), Q("cache", u"Bandeau devant le rail", "bool", D["cache"])]
    teinte = lambda nom, lab: Q(nom, lab, "color", (160, 60, 50))
    matieres = [_matiere("mat_vantail", u"Vantail"), teinte("coul_vantail", u"Teinte du vantail"), _matiere("mat_bati", u"Bâti"), teinte("coul_bati", u"Teinte du bâti"),
                _matiere("mat_chambranle", u"Chambranle"), teinte("coul_chambranle", u"Teinte du chambranle"), _matiere("mat_vitrage", u"Vitrage"),
                _matiere("mat_quincaillerie", u"Quincaillerie (poignée, paumelles, rail)"), teinte("coul_quincaillerie", u"Teinte de la quincaillerie")]
    return general, [(u"Dimensions", dimensions), (u"Ouverture", ouverture), (u"Vantail", vantail), (u"Bâti", bati), (u"Matières", matieres)]


def contraindre(vals, changed=""):
    import gdl_porte as G
    v = dict(vals)
    if changed == "taille" and v.get("taille") == P.LIBRE:
        v["taille"] = P.LIBRE
    if changed == "bloc_vantail" and v.get("bloc_vantail"):
        v["decor"] = "bloc"
    if changed == "bloc_poignee" and v.get("bloc_poignee"):
        v["poignee"] = "bloc"
    r = G.normaliser(v, changed)
    r["sens"] = ""
    return r


habillage = porte_habillage.habillage
