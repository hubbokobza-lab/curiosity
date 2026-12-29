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
import sys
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


# Fenêtres fermées et mémoire. Le Python de Rhino 8 et 9 ne rend jamais deux choses (mesuré le 29/12/2026, Rhino 9) :
# un contrôle auquel on a fait « Evenement += f » sans le « -= » correspondant, et tout objet d'une classe Python
# dérivée d'un contrôle Eto. Chaque fenêtre fermée restait donc entière en mémoire, vue 3D comprise, jusqu'à la
# fermeture de Rhino. liberer() débranche tout et vide les objets dérivés : il n'en reste que des coquilles.
# Débrancher ne suffit pas pour les contrôles qui ont été affichés (30/12/2026) : liberer() les rend un par un.
# Ne pas appeler Dispose() sur la fenêtre : sur Mac, cela en recrée une, vide.
_series = [0]           # fenêtres en cours de construction ou ouvertes, la dernière au bout
_compte = [0]
_poses = []             # gestionnaires posés, dans l'ordre
_EVENEMENTS = {}        # classe -> noms de ses événements


class _Gestionnaire(object):
    """Ceux d'une même fenêtre ont le même hash, et c'est par lui que Python.NET compare : « x.Click -= l'un d'eux »
    en retire un de cette fenêtre, sans avoir à retenir lequel est branché où."""

    def __init__(self, f, muet):
        self.f, self.muet, self.serie = f, muet, _series[-1]

    def __hash__(self):
        return self.serie

    def __call__(self, *a):
        if self.f is None:      # fenêtre fermée
            return None
        try:
            return self.f(*a)
        except Exception:
            signaler_erreur(self.muet)


def protege(f, muet=False):
    """f, dont aucune exception ne sort."""
    g = _Gestionnaire(f, muet)
    if len(_series) > 1:
        _poses.append(g)
    if sys.version_info[0] >= 3:
        return g
    return lambda *a: g(*a)     # IronPython (Rhino 7) : une vraie fonction


def marque():
    """À appeler avant de construire une fenêtre ; rendre le résultat à liberer() quand elle est fermée."""
    _compte[0] += 1
    _series.append(_compte[0])
    return len(_series) - 1, len(_poses)


def _evenements(x):
    c = type(x)
    if c not in _EVENEMENTS:
        _EVENEMENTS[c] = sorted(set(n for k in c.__mro__ for n, v in vars(k).items() if type(v).__name__ == "EventObject"))
    return _EVENEMENTS[c]


def _debrancher(x, g):
    for n in _evenements(x):
        try:
            while True:
                getattr(x, n).__isub__(g)
        except Exception:       # plus aucun gestionnaire de cette fenêtre sur cet événement
            pass


def liberer(repere, fenetre=None, *autres):
    """Fenêtre fermée : rend sa mémoire. « autres » : ses minuteries, qui ne sont pas dans l'arbre des contrôles.
    Lire avant tout ce dont on a besoin (valeurs choisies…) : les attributs Python de la fenêtre sont effacés."""
    rang, debut = repere
    serie = _series[rang]
    del _series[rang:]
    poses, _poses[debut:] = _poses[debut:], []
    try:
        if sys.version_info[0] >= 3 and fenetre is not None:
            import Eto.Drawing as ed
            temoin = _Gestionnaire(None, True)
            temoin.serie = serie
            controles = [fenetre] + list(fenetre.Children)
            for x in controles + list(autres):
                _debrancher(x, temoin)
            fenetre.DefaultButton = fenetre.AbortButton = None
            derives = [x for x in controles if getattr(x, "__dict__", None) is not None]
            for x in derives:                 # d'une classe Python dérivée d'un contrôle Eto : à vider
                if hasattr(x, "Content"):
                    x.Content = None
                if x is not fenetre:
                    x.Detach()                # sinon elle retient son parent, donc tout le reste
            fenetre.Content = None
            for x in reversed(controles[1:]):  # les enfants avant leur parent, sinon le parent déjà rendu les refuse
                # jamais la vue 3D : Rhino la détruit lui-même, une seconde fois la ferait planter
                if not (type(x).__module__ or "").startswith("Rhino"):
                    try:
                        x.Dispose()           # sinon macOS garde ceux qui ont été affichés (champs, étiquettes, listes)
                    except Exception:
                        pass
            for x in derives:
                x.__dict__.clear()
            petit = ed.Size(1, 1)
            fenetre.MinimumSize = petit
            fenetre.ClientSize = petit
    except Exception:
        signaler_erreur(True)
    for g in poses:
        g.f = None
