# -*- coding: utf-8 -*-
u"""« Mettre à jour depuis le bloc », dans la fenêtre d'options : ce que dit la ligne et ce que fait le bouton. Sans Rhino ni Eto ;
la mécanique est dans gdl_bloc_source. Un générateur inscrit dans gdl_bloc_source.GENERATEURS a le bouton sans rien écrire.

Un objet fait de plusieurs pièces (mur-rideau) est désigné par n'importe laquelle.

La fenêtre (gdl_core.OptionsDialog, argument blocs) ne demande que ceci :
    roles       réglages qui désignent un bloc : le bouton va dans leur onglet
    etat()      (utilise un bloc du dessin, mise à jour utile, phrase)
    refaire()   refait l'objet posé et rend la phrase à afficher
    oid         l'objet posé, à relire après la fenêtre : son identifiant peut avoir changé
    refait      vrai si l'objet a été refait pendant que la fenêtre était ouverte"""

TITRE = u"Mettre à jour depuis le bloc"
IMMEDIAT = u" La mise à jour se fait tout de suite, « Annuler » ne la défait pas."


class Blocs(object):
    def __init__(self, doc, oid, source, module):
        self.doc, self.oid, self.source, self.module = doc, oid, source, module
        self.roles = []
        for r in getattr(module, "ROLES_BLOCS", None) or getattr(module, "ROLES", None) or sorted(module.LIBELLES_ROLES):
            self.roles += [r, r + "_src"]        # un rôle est réglé par son champ, ou par « <rôle>_src » à côté du composant
        self.refait = False

    def etat(self):
        S = self.source
        obj = self.doc.Objects.FindId(self.oid)
        etats, actuel = S.etat(self.doc, obj) if obj is not None else ({}, {})
        if not etats:
            return False, False, u""
        libelles = getattr(self.module, "LIBELLES_ROLES", None) or {}
        if S.a_refaire(etats) is None:
            return True, False, S.phrase(getattr(self.module, "NOM_OBJET", u"Objet"), etats, actuel, libelles,
                                         getattr(self.module, "MASCULIN", False))
        dit = lambda r: u"« %s » (%s)" % (S.nom_de(actuel[r].get("source")), libelles.get(r, r))
        changes = [dit(r) for r in sorted(etats) if etats[r] == S.MODIFIE]
        if changes:
            debut = u"Le bloc %s a changé" % changes[0] if len(changes) == 1 else u"Les blocs %s ont changé" % u", ".join(changes)
            return True, True, debut + u" depuis la pose." + IMMEDIAT
        if S.INCONNU in etats.values():
            return True, True, u"Posé sans repère sur ses blocs : impossible de dire s'ils ont changé." + IMMEDIAT
        return True, False, u"Rien n'a changé dans le bloc depuis la pose."

    def refaire(self):
        r = self.source.mettre_a_jour(self.doc, [self.oid], bavard=False)
        if r["refaits"]:
            self.oid, self.refait = r["refaits"][0], True
        return r["phrase"]


def pour(doc, oid):
    """Blocs de l'objet posé, ou None si son générateur ne sait pas se refaire depuis ses blocs."""
    try:
        import gdl_bloc_source as S
        obj = doc.Objects.FindId(oid) if oid else None
        module = S._generateur(obj) if obj is not None else None
        return Blocs(doc, oid, S, module) if module is not None else None
    except Exception as ex:      # la fenêtre doit s'ouvrir même si l'état des blocs ne se lit pas
        print("blocs du dessin : %s" % ex)
        return None


def onglet(pages, roles):
    """Rang de l'onglet du bouton, pages = [[réglages], …] : celui des réglages qui désignent les blocs, sinon le dernier."""
    comptes = [len([n for n in noms if n in roles]) for noms in pages]
    return comptes.index(max(comptes)) if comptes and max(comptes) else len(pages) - 1
