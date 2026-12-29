# -*- coding: utf-8 -*-
"""Gestionnaires d'événements Eto protégés.

Sur Mac, une exception Python qui sort d'un gestionnaire (Click, TextChanged…) ferme Rhino ; ailleurs, le comportement
varie d'une version à l'autre. Tout gestionnaire de Curiosity passe donc par protege(f) :
    bouton.Click += protege(self._ok)
L'erreur est écrite dans la ligne de commande et dans un journal (chemin : journal()), puis annoncée par un message
court, une seule fois par erreur et par session. protege(f, muet=True) : sans message, pour ce qui se répète
(Paint, MouseMove, minuterie). tools/test_gestionnaires.py refuse un gestionnaire non protégé.
Compatible Rhino 7 (IronPython 2.7), 8 et 9."""
from __future__ import division, print_function, absolute_import
import io
import os
import time
import traceback

TAILLE_MAX = 500000    # octets : au-delà, le journal repart de zéro
_dites = set()         # erreurs déjà annoncées par un message
_dans_message = [False]


def journal():
    """Chemin du fichier journal des erreurs."""
    try:
        import gdl_sync
        d = gdl_sync.dossier()
    except Exception:
        d = os.path.expanduser("~")
    return os.path.join(d, "erreurs.log")


def _texte(t):
    return t if isinstance(t, type(u"")) else t.decode("utf-8", "replace")


def noter(trace):
    """Ajoute une trace au journal ; rend son chemin, ou None si l'écriture est impossible."""
    try:
        f = journal()
        d = os.path.dirname(f)
        if not os.path.isdir(d):
            os.makedirs(d)
        neuf = os.path.exists(f) and os.path.getsize(f) > TAILLE_MAX
        with io.open(f, "wb" if neuf else "ab") as s:
            s.write((u"%s\n%s\n" % (_texte(time.strftime("%Y-%m-%d %H:%M:%S")), _texte(trace))).encode("utf-8"))
        return f
    except Exception:
        return None


def signaler_erreur(muet=False):
    """À appeler dans un except : trace en ligne de commande et au journal, message court. Ne lève jamais d'exception."""
    try:
        trace = _texte(traceback.format_exc())
        cle = trace[-400:]
        if muet and cle in _dites:
            return          # une vue qui se redessine ne remplit pas le journal
        print(u"Curiosity, erreur :\n" + trace)
        f = noter(trace)
        nouvelle = cle not in _dites
        _dites.add(cle)
        if muet or not nouvelle or _dans_message[0]:
            return
        _dans_message[0] = True
        try:
            import Eto.Forms as ef
            derniere = (trace.strip().splitlines() or [u""])[-1]
            ef.MessageBox.Show(u"Cette action n'a pas abouti. Rhino et le dessin ne sont pas touchés.\n\n%s\n\nDétail : %s"
                               % (derniere[:200], f or u"ligne de commande de Rhino"), u"Curiosity")
        finally:
            _dans_message[0] = False
    except Exception:
        pass


def protege(f, muet=False):
    """f, dont aucune exception ne sort."""
    def g(*a):
        try:
            return f(*a)
        except Exception:
            signaler_erreur(muet)
    return g
