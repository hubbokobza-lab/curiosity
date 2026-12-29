# -*- coding: utf-8 -*-
"""Interpréteur GDL (script 3D) : exécution pas à pas d'instructions déjà découpées."""
from __future__ import division, print_function, absolute_import
import math
import random
import re
import collections
from . import matrix as M
from .lexer import logical_statements
import copy
from .params import GArray, GDict, garray_of
from . import binaire
from .polyops import PolyOps
from .polyline import contours_from_status
from .scene import Scene, Shape

MAX_STEPS = 3000000
MAX_DEPTH = 40

# ----------------------------------------------------------------------------
# Expressions
# ----------------------------------------------------------------------------
PREC = {"or": 1, "|": 1, "exor": 1, "and": 2, "&": 2,
        "=": 3, "<>": 3, "#": 3, "><": 3, "<": 3, ">": 3, "<=": 3, ">=": 3,
        "+": 4, "-": 4, "*": 5, "/": 5, "%": 5, "mod": 5, "^": 7, "**": 7}
WORD_OPS = ("and", "or", "exor", "mod")


class Parser(object):
    def __init__(self, toks, pos=0):
        self.t, self.i = toks, pos

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def accept(self, type_, value=None):
        tok = self.peek()
        if tok is not None and tok.type == type_ and (value is None or tok.value == value):
            self.i += 1
            return tok
        return None

    def _binop(self, tok):
        if tok is None:
            return None
        if tok.type == "OP" and tok.value in PREC:
            return tok.value
        if tok.type == "ID" and tok.value in WORD_OPS:
            return tok.value
        return None

    def expr(self, minp=0):
        left = self.unary()
        while True:
            op = self._binop(self.peek())
            if op is None:
                break
            p = PREC[op]
            if p < minp:
                break
            self.i += 1
            right = self.expr(p if op in ("^", "**") else p + 1)
            left = ("bin", op, left, right)
        return left

    def unary(self):
        tok = self.peek()
        if tok is None:
            raise ValueError("expression incomplète")
        if tok.type == "OP" and tok.value == "-":
            self.i += 1
            return ("un", "-", self.expr(7))
        if tok.type == "OP" and tok.value == "+":
            self.i += 1
            return self.expr(7)
        return self.primary()

    def primary(self):
        tok = self.peek()
        self.i += 1
        if tok.type == "NUM":
            return ("num", tok.value)
        if tok.type == "STR":
            return ("str", tok.value)
        if tok.type == "OP" and tok.value == "(":
            e = self.expr()
            self.accept("OP", ")")
            return e
        if tok.type == "ID":
            name = tok.value
            if self.accept("OP", "("):
                args = []
                if not self.accept("OP", ")"):
                    while True:
                        args.append(self.expr())
                        if self.accept("OP", ","):
                            continue
                        self.accept("OP", ")")
                        break
                return ("call", name, args)
            ops = self.suffixes()
            if not ops:
                return ("var", name)
            if len(ops) == 1 and ops[0][0] == "i":
                return ("idx", name, ops[0][1])
            return ("path", name, ops)
        raise ValueError("jeton inattendu : %r" % tok)

    def suffixes(self):
        """Suite de [indices] et de .champ après un nom (tableaux et dictionnaires)."""
        ops = []
        while True:
            tok = self.peek()
            if tok is None or tok.type != "OP":
                return ops
            if tok.value == "[":
                self.i += 1
                idx = []
                while True:
                    idx.append(self.expr())
                    if self.accept("OP", ","):
                        continue
                    self.accept("OP", "]")
                    break
                if ops and ops[-1][0] == "i":
                    ops[-1] = ("i", ops[-1][1] + idx)  # a[i][j] = a[i, j] (tableau 2D)
                else:
                    ops.append(("i", idx))
            elif tok.value == "." and self.i + 1 < len(self.t) and self.t[self.i + 1].type == "ID":
                ops.append(("f", self.t[self.i + 1].value))
                self.i += 2
            else:
                return ops

    def arglist(self):
        """Liste d'expressions séparées par des virgules, jusqu'à la fin."""
        out = []
        if self.peek() is None:
            return out
        while True:
            out.append(self.expr())
            if not self.accept("OP", ","):
                break
        return out


class Multi(list):
    """Résultat de GET(n) : plusieurs valeurs à insérer dans une liste d'arguments."""


def _round_half_away(x):
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


FUNCS = {
    "abs": abs, "acs": lambda x: math.degrees(math.acos(max(-1, min(1, x)))),
    "asn": lambda x: math.degrees(math.asin(max(-1, min(1, x)))),
    "atn": lambda x: math.degrees(math.atan(x)),
    "cos": lambda x: math.cos(math.radians(x)), "sin": lambda x: math.sin(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "ceil": math.ceil, "int": math.trunc, "frac": lambda x: x - math.trunc(x),
    "round_int": _round_half_away, "sgn": lambda x: (x > 0) - (x < 0),
    "sqr": math.sqrt, "exp": math.exp, "log": math.log10,
    "bittest": lambda x, b: float((int(x) >> int(b)) & 1),
    "min": min, "max": max, "not": lambda x: 0.0 if x else 1.0,
    "fra": lambda x: x - math.trunc(x),
}

# Globales Archicad : valeurs d'un objet posé seul (pas de mur hôte, pas de symétrie).
# Les murs ont une épaisseur plausible pour que les accessoires de mur restent lisibles.
GLOBALS = {
    "symb_mirrored": 0.0, "symb_rotangle": 0.0, "symb_pos_x": 0.0, "symb_pos_y": 0.0,
    "symb_pos_z": 0.0, "symb_elev": 0.0, "symb_view_pen": 1.0, "symb_mat": 0.0,
    "symb_sect_pen": 1.0, "symb_fill_pen": 1.0, "symb_fbgd_pen": 0.0, "symb_sect_fill": 0.0,
    "symb_line_type": 1.0, "symb_a_size": 1.0, "symb_b_size": 1.0, "symb_z_size": 1.0,
    "wall_thickness": 0.3, "wall_height": 3.0, "wall_incl": 0.0, "wall_skins_number": 0.0,
    "wall_start_thickness": 0.3, "wall_end_thickness": 0.3, "wall_resol": 36.0,
    "wall_mat_a": 0.0, "wall_mat_b": 0.0, "wall_mat_edge": 0.0, "wall_bmat": 0.0,
    "wall_view_pen": 1.0, "wall_sect_pen": 1.0, "wall_fill": 0.0, "wall_linetype": 1.0,
    "wall_comps_name": "", "wall_direction": 0.0,
    "wido_sill": 0.0, "wido_reveal_side": 0.0, "wido_orig_dist": 0.0, "wido_position": 0.0,
    "wido_frame_thickness": 0.0, "wido_reveal_on": 0.0, "wido_right_jamb": 0.0, "wido_left_jamb": 0.0,
}

# Globales GLOB_ dont 0 ne convient pas. Options de vue du modèle : murs-rideaux en 3D détaillé
# (DETLEVEL3D_DETAILED = 4) ; à 0, panneaux et cadres sortaient en simple plan.
GLOB_DEFAUTS = {
    "glob_mvo_cwpanel_detlevel": 4.0, "glob_mvo_cwframe_detlevel": 4.0,
    "glob_mvo_cwacc_detlevel": 4.0, "glob_mvo_cwjunct_detlevel": 4.0,
}

# LIBRARYGLOBAL : réglages de vue que les macros des portes et fenêtres lisent en 3D, à leur valeur
# par défaut d'Archicad (bibliothèque 27 : 2 = détaillé ; Doors and Windows : 3 = complet).
LIBRARY_GLOBALS = {
    ("lg_dwsymbsettings", "iwindowmvodetlevel3d"): 2.0,
    ("lg_dwsymbsettings", "idoormvodetlevel3d"): 2.0,
    ("dw_mvosettings", "iwindow3ddetlevel"): 3.0,
    ("dw_mvosettings", "idoor3ddetlevel"): 3.0,
    ("dw_mvosettings", "bwindow3dhandles"): 1.0,
    ("dw_mvosettings", "bdoor3dhandles"): 1.0,
    ("frasui_globaloptions", "opline3dview"): 0.0,  # traits d'ouverture dessinés sur les vantaux en 3D
}
# GLOB_SCRIPT_TYPE vu par le script maître pendant la 3D (Archicad : 3). 0 : ancien comportement.
SCRIPT_TYPE = 3

# GLOB_* : contexte d'exécution. run_part simule la vue 3D (script 3D, GLOB_CONTEXT 3) ;
# les autres GLOB_* valent GLOB_DEFAUTS, sinon 0 (sauf ceux qu'un script affecte lui-même).
GLOB_3D = {"glob_script_type": 3.0, "glob_context": 3.0, "glob_view_type": 3.0, "glob_scale": 100.0}

# REQUEST(question, nom, var1, ...) : réponses hors Archicad. Valeurs (liste) ou None = échec (0).
REQUESTS = {
    "working_length_unit": ["%.2m"], "calc_length_unit": ["%.2m"], "calc_area_unit": ["%.2sqm"],
    "calc_volume_unit": ["%.2cum"], "calc_angle_unit": ["%.2dd"], "name_of_program": ["ARCHICAD"],
    "view_rotangle": [0.0], "height_of_style": [0.0],
}


def _gdl_number_format(fmt, x):
    """STR("%[flags][largeur][.précision]conv", x) pour les conversions courantes."""
    m = re.match(r"%([-+ 0#~^]*)(\d*)(?:\.(\d+))?([a-z]+)", fmt or "")
    if not m:
        return str(x)
    prec = int(m.group(3)) if m.group(3) is not None else 2
    conv = m.group(4)
    k = {"mm": 1000.0, "cm": 100.0, "dm": 10.0, "m": 1.0, "sqmm": 1e6, "sqcm": 1e4, "sqm": 1.0,
         "cum": 1.0, "ffi": 1 / 0.3048, "fi": 1 / 0.0254, "fdi": 1 / 0.3048, "df": 1 / 0.3048,
         "di": 1 / 0.0254}.get(conv, 1.0)
    try:
        v = float(x) * k
    except (TypeError, ValueError):
        return str(x)
    if conv == "e":
        out = "%.*e" % (prec, v)
    else:
        out = "%.*f" % (prec, v)
    if m.group(2):
        out = out.rjust(int(m.group(2)), "0" if "0" in m.group(1) else " ")
    return out

CONTROL = ("if", "else", "endif", "for", "next", "while", "endwhile", "repeat", "until", "do",
           "gosub", "goto", "return", "end", "del", "dim", "call", "parameters")
IGNORED = ("unid", "shadow", "model", "lock", "tolerance", "rad", "fill", "line_type",
           "style", "status", "sect_attrs", "rem", "text2", "richtext", "coor", "set",
           "define", "ac_show2dhotspotsin3d", "building_material", "sect_fill",
           "file_dependence", "wallniche", "wallhole", "wallblock", "light",
           "toler", "hotline", "hotarc", "closeaddonscope", "preparefunction", "vardim", "request", "line2", "rect2",
           "poly2", "poly2_", "circle2", "arc2", "project2", "fragment2", "drawing2",
           # découpes du mur ou du toit hôte : sans objet hors Archicad
           "cwall_", "xwall_", "xwall_{2}", "cwall_{2}", "croof_", "bwall_", "bwall_{2}")


class Stmt(object):
    __slots__ = ("toks", "kind", "name", "cache", "jump", "jump2")

    def __init__(self, toks):
        if len(toks) > 2 and toks[0].type == "ID" and toks[0].value == "let":
            toks = toks[1:]  # LET x = ... : affectation explicite
        self.toks, self.cache, self.jump, self.jump2 = toks, None, None, None
        t0 = toks[0]
        self.name = t0.value if t0.type == "ID" else None
        if t0.type in ("NUM", "STR") and len(toks) == 1:
            self.kind = "label"
        elif t0.type == "ID" and len(toks) > 1 and toks[1].type == "OP" and toks[1].value in ("=", "[", "."):
            self.kind = "assign"
        elif self.name == "if":
            self.kind = "if"
            self.kind = "if_block" if self._block_if() else "if_single"
        elif self.name in CONTROL:
            self.kind = self.name
        else:
            self.kind = "cmd"

    def _block_if(self):
        for i, t in enumerate(self.toks):
            if t.type == "ID" and t.value == "then":
                return i == len(self.toks) - 1
        return False


class Script(object):
    def __init__(self, text):
        self.stmts = [Stmt(t) for t in logical_statements(text)]
        self.labels = {}
        self._structure()

    @staticmethod
    def label_key(v):
        if isinstance(v, (int, float)):
            return str(int(round(v)))
        return str(v).strip().lower()

    def _structure(self):
        st = self.stmts
        stack = []
        for i, s in enumerate(st):
            if s.kind == "label":
                self.labels[self.label_key(s.toks[0].value)] = i
            elif s.kind == "if_block":
                stack.append(("if", i))
            elif s.kind == "else":
                for k in range(len(stack) - 1, -1, -1):
                    if stack[k][0] == "if" and st[stack[k][1]].jump is None:
                        st[stack[k][1]].jump = i
                        stack.append(("else", i))
                        break
            elif s.kind == "endif":
                while stack:
                    kind, j = stack.pop()
                    if kind == "else":
                        st[j].jump = i
                    else:
                        if st[j].jump2 is None:
                            st[j].jump2 = i
                        if st[j].jump is None:
                            st[j].jump = i
                        break
            elif s.kind == "while" and stack and stack[-1][0] == "do" and not (
                    s.toks[-1].type == "ID" and s.toks[-1].value == "do"):
                # DO … WHILE condition : boucle à test final (le WHILE à boucle initiale finit par DO)
                j = stack.pop()[1]
                s.kind, s.jump = "dowhile", j
            elif s.kind in ("for", "while", "repeat", "do"):
                stack.append((s.kind, i))
            elif s.kind in ("next", "endwhile", "until"):
                want = {"next": "for", "endwhile": "while", "until": "repeat"}[s.kind]
                for k in range(len(stack) - 1, -1, -1):
                    if stack[k][0] == want:
                        j = stack[k][1]
                        del stack[k:]
                        st[j].jump, s.jump = i, j
                        break


class Frame(object):
    def __init__(self, script, env, part_name, tf_base):
        self.script, self.env, self.part = script, env, part_name
        self.pc, self.calls, self.loops, self.tf_base = 0, [], [], tf_base


class StopScript(Exception):
    pass


def _aplatir(v, cible):
    """Valeur renvoyée par une macro. Un tableau 2D reçu dans une variable déclarée 1D
    est aplati ligne par ligne, comme dans Archicad (CWPolygonalCount, Panneau angle MR)."""
    v = copy.deepcopy(v)
    if isinstance(v, GArray) and v.d2 and isinstance(cible, GArray) and not cible.d2:
        plat = GArray()
        for i in range(1, v.d1 + 1):
            for j in range(1, v.d2 + 1):
                plat.set([(i - 1) * v.d2 + j], v.data.get((i, j), 0.0))
        return plat
    return v


class Interpreter(object):
    def __init__(self, library):
        self.lib = library
        # Scripts découpés : gardés par la bibliothèque, donc communs à tous ses interpréteurs. Chaque pièce posée crée
        # le sien, et relire puis redécouper les macros prenait la moitié du temps d'une cuisine.
        self.scripts = getattr(library, "scripts", None)
        if self.scripts is None:
            self.scripts = {}
        self.hote = {}

    # -- API ---------------------------------------------------------------
    def run_part(self, part, overrides=None, resol=18, hote=None):
        """hote : globales fournies par l'élément hôte Archicad (ex. RAILINGPOST_TOP_COORD pour un
        poteau de garde-corps), noms en minuscules. Par défaut : contexte type (gdl/hote.py)."""
        if hote is None:
            from .hote import contexte_defaut
            hote = contexte_defaut(part)
        self.hote = dict((k.lower(), v) for k, v in hote.items())
        self.scene = Scene()
        self.m, self.tf = M.IDENTITY, []
        self.cuts, self.put, self.depth, self.steps = [], collections.deque(), 0, 0
        self.style = {"font": "Arial", "size": 3.0, "anchor": 1}
        self.styles = {}
        self.material, self.pen, self.resol = 0, 1, resol
        self.mesh = {"v": [], "e": [], "p": []}
        self.groups, self.gstack, self.ginv, self.gsaved, self.gcount = {}, [], [], [], 0
        self.seen_warn = set()
        self.rng = random.Random(part.name)
        self.globs = GLOB_3D
        env = self._new_env(part)
        if env.get("idetlevel3d") == 2:
            # 3D « selon échelle » n'existe pas (Archicad le retire des valeurs permises) : par options de vue
            env["idetlevel3d"] = 1.0
        # Globales du mur hôte (WALL_*, WIDO_*, SYMB_*) : visibles de l'objet et de toutes ses macros
        self.ctx = {}
        for k, v in (overrides or {}).items():
            if k.lower() in GLOBALS:
                self.ctx[k.lower()] = v
            else:
                env[k.lower()] = garray_of(v)
        if "wido_frame_thickness" not in self.ctx and "gs_frame_thk" in env:
            # Archicad la tire de l'épaisseur de cadre de la porte ou fenêtre : on prend gs_frame_thk
            self.ctx["wido_frame_thickness"] = env["gs_frame_thk"]
        self._vantaux_doubles(part, env)
        if u"fra-sui" in part.path.lower():
            self._parametres(part, env)
        self._run_scripts(part, env)
        self._epaisseur_probable()
        return self.scene

    PASSES_PARAMETRES = 3

    def _parametres(self, part, env):
        """Exécute les scripts de paramètres (maître + vl.gdl) de l'objet et de ses macros, comme Archicad
        après une modification : largeur du trou, du vantail, des meneaux... suivent la largeur demandée.
        Les instructions PARAMETERS des macros changent les paramètres de l'objet (env). Archicad relance
        le script tant que des valeurs changent : ici, PASSES_PARAMETRES fois au plus."""
        garde = (self.scene, self.steps, self.put, self.m, self.tf)
        self._mode_params = True
        try:
            for _passe in range(self.PASSES_PARAMETRES):
                self.scene, self.steps, self.put = Scene(), 0, collections.deque()
                self.modifs = []
                self._run_scripts(part, copy.deepcopy(env))
                change = False
                for nom, ops, val in self.modifs:
                    if nom not in env:
                        continue
                    if self._path_get(("path", nom, [("i", [("num", i) for i in o[1]]) for o in ops]), env, warn=False) != val:
                        change = True
                        self._path_set(nom, ops, val, env)
                if not change:
                    break
        finally:
            self._mode_params = False
            self.scene, self.steps, self.put, self.m, self.tf = garde

    OUVERTURE_DOUBLE = re.compile(r"^\s*iOpeningMethod\s*=\s*2\b", re.I | re.M)
    # type d'ouvrant à 1 vantail -> le même à 2 vantaux (GeneralDoorUnit, script de paramètres)
    VANTAUX_DOUBLES = {1.0: 5.0, 3.0: 6.0}

    def _vantaux_doubles(self, part, env):
        # Les portes doubles (iOpeningMethod = 2 dans leur script maître) sont enregistrées avec un
        # ouvrant à 1 vantail ; Archicad le passe à 2 vantaux dans le script de paramètres de
        # GeneralDoorUnit, que le moteur n'exécute pas. Sans cela : un seul vantail de toute la largeur.
        v = env.get("gs_leaf_optype_m")
        if v is None:
            return
        try:
            v = float(v)
        except (TypeError, ValueError):
            return
        if v not in self.VANTAUX_DOUBLES:
            return
        maitre = part.script("1d.gdl") if hasattr(part, "script") else None
        if maitre and self.OUVERTURE_DOUBLE.search(maitre):
            env["gs_leaf_optype_m"] = self.VANTAUX_DOUBLES[v]

    EPAISSEUR_PROBABLE = 0.01  # m

    def _epaisseur_probable(self):
        # Objet fait seulement de contours à plat (POLY_ : Tapis…) : Archicad le montre sans épaisseur.
        # Dans Rhino on lui donne une épaisseur probable de 1 cm, pour qu'il soit un solide visible.
        sh = self.scene.shapes
        if sh and all(s.kind == "poly" for s in sh):
            for s in sh:
                s.kind, s.params = "prism", dict(s.params, h=self.EPAISSEUR_PROBABLE)

    def run_2d(self, part, overrides=None):
        """Exécute script maître + script 2D, pour les HOTSPOT2 (scene.hotspots, z = 0).

        Les commandes de dessin 2D sont ignorées ; ADD2 / ROT2 / MUL2 déplacent le repère.
        """
        from .hote import contexte_defaut
        self.hote = dict((k.lower(), v) for k, v in contexte_defaut(part).items())
        self.scene = Scene()
        self.m, self.tf = M.IDENTITY, []
        self.cuts, self.put, self.depth, self.steps = [], collections.deque(), 0, 0
        self.style = {"font": "Arial", "size": 3.0, "anchor": 1}
        self.styles = {}
        self.material, self.pen, self.resol = 0, 1, 18
        self.mesh = {"v": [], "e": [], "p": []}
        self.groups, self.gstack, self.ginv, self.gsaved, self.gcount = {}, [], [], [], 0
        self.seen_warn = set()
        self.rng = random.Random(part.name)
        env = self._new_env(part)
        for k, v in (overrides or {}).items():
            env[k.lower()] = garray_of(v)
        self._mode2d = True
        try:
            self._run_scripts(part, env)
        finally:
            self._mode2d = False
        self.scene.shapes = []  # le 2D ne produit pas de volumes
        return self.scene

    def run_ui(self, part, values=None, modpar=""):
        """Exécute script maître + script des valeurs (vl.gdl).

        Rend (env, listes, cachés) : env après les « parameters x = ... »,
        listes {param: {"choices": [...], "labels": [...], "range": (lo, hi)}},
        cachés : ensemble de noms de paramètres masqués.
        """
        self.scene = Scene()
        self.m, self.tf = M.IDENTITY, []
        self.cuts, self.put, self.depth, self.steps = [], collections.deque(), 0, 0
        self.material, self.pen, self.resol = 0, 1, 18
        self.mesh = {"v": [], "e": [], "p": []}
        self.groups, self.gstack, self.ginv, self.gsaved, self.gcount = {}, [], [], [], 0
        self.lists, self.hidden = {}, set()
        self.globs, self.ctx = {}, {}
        self.hote = {}
        self.rng = random.Random(part.name)
        env = self._new_env(part)
        for k, v in (values or {}).items():
            env[k.lower()] = garray_of(v)
        env["glob_modpar_name"] = modpar
        key = (part.path, "1d+vl")
        if key not in self.scripts:
            m, t = part.script("1d.gdl") or "", part.script("vl.gdl") or ""
            self.scripts[key] = Script(m + "\n" + t) if t else None
        sc = self.scripts[key]
        if sc is not None:
            self._ui_mode = True
            fr = Frame(sc, env, part.name, 0)
            try:
                self._run(fr)
            except StopScript:
                pass
            self._ui_mode = False
        return env, self.lists, self.hidden

    # -- avertissements ------------------------------------------------------
    def warn(self, category, text):
        d = self.scene.report[category]
        d[text] = d.get(text, 0) + 1

    # -- scripts -------------------------------------------------------------
    def _script(self, part, name):
        key = (part.path, name)
        if key not in self.scripts:
            text = part.script(name)
            self.scripts[key] = Script(text) if text else None
        return self.scripts[key]

    def _new_env(self, part):
        env = {}
        for k, v in part.params.defaults.items():
            if isinstance(v, (GArray, GDict)):
                v = copy.deepcopy(v)
            env[k] = v
        return env

    def _script3d(self, part):
        nom = "vl" if getattr(self, "_mode_params", False) else "2d" if getattr(self, "_mode2d", False) else "3d"
        key = (part.path, "1d+" + nom)
        if key not in self.scripts:
            m, t = part.script("1d.gdl") or "", part.script(nom + ".gdl") or ""
            self.scripts[key] = Script(m + "\n" + t) if (m or t) else None
        return self.scripts[key]

    def _run_scripts(self, part, env, only3d=False):
        for sc in (self._script3d(part),):
            if sc is None:
                continue
            fr = Frame(sc, env, part.name, len(self.tf))
            fr.dossier = getattr(part, "path", None)
            cut_base = len(self.cuts)
            mesh_saved, self.mesh = self.mesh, {"v": [], "e": [], "p": []}
            try:
                self._run(fr)
            except StopScript:
                pass
            if self.mesh["p"]:
                self.c_body([], fr, None)  # corps implicite en fin de script
            self.mesh = mesh_saved
            del self.cuts[cut_base:]
            self._unwind(fr)

    def _unwind(self, fr):
        while len(self.tf) > fr.tf_base:
            self.m = self.tf.pop()

    def _run(self, fr):
        st = fr.script.stmts
        n = len(st)
        while fr.pc < n:
            self.steps += 1
            if self.steps > MAX_STEPS:
                self.scene.report["errors"].append("limite d'instructions atteinte (%s)" % fr.part)
                raise StopScript()
            s = st[fr.pc]
            fr.pc += 1
            self._fr = fr
            try:
                self._exec(s, fr)
            except StopScript:
                raise
            except Exception as ex:  # une instruction qui échoue ne doit pas tout arrêter
                self.scene.report["errors"].append("%s : %s : %s" % (fr.part, s.name or s.kind, ex))

    # -- évaluation ----------------------------------------------------------
    def getvar(self, name, env):
        if name in env:
            return env[name]
        if name == "pi":
            return math.pi
        if name == "nsp":
            return float(len(self.put))
        if name == "glob_script_type":  # 3 : script 3D ; 5 : script des paramètres (run_ui)
            return 5.0 if getattr(self, "_ui_mode", False) or getattr(self, "_mode_params", False) else float(SCRIPT_TYPE)
        if name.startswith("glob_"):
            return getattr(self, "globs", {}).get(name, GLOB_DEFAUTS.get(name, 0.0))
        if name in GLOBALS:
            return getattr(self, "ctx", {}).get(name, GLOBALS[name])
        if name in self.hote:
            v = self.hote[name]
            return copy.deepcopy(v) if isinstance(v, (GArray, GDict)) else v
        self.warn("variables", name)
        return 0.0

    def ev(self, n, env):
        k = n[0]
        if k == "num" or k == "str":
            return n[1]
        if k == "var":
            return self.getvar(n[1], env)
        if k == "idx":
            arr = env.get(n[1])
            if arr is None:
                arr = self.hote.get(n[1])
            idx = [self.ev(i, env) for i in n[2]]
            if isinstance(arr, GArray):
                return arr.get(idx, 0.0)
            self.warn("variables", n[1] + "[]")
            return 0.0
        if k == "path":
            return self._path_get(n, env)
        if k == "un":
            return -self.ev(n[2], env)
        if k == "bin":
            return self._binary(n[1], self.ev(n[2], env), self.ev(n[3], env))
        if k == "call":
            return self._function(n[1], n[2], env)
        raise ValueError("nœud inconnu %r" % (k,))

    def _binary(self, op, a, b):
        if op == "+":
            return a + b if not (isinstance(a, str) or isinstance(b, str)) else str(a) + str(b)
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return a / b if b else 0.0
        if op in ("%", "mod"):
            return math.fmod(a, b) if b else 0.0
        if op in ("^", "**"):
            try:
                return a ** b
            except (ValueError, ZeroDivisionError, OverflowError):
                return 0.0
        if op == "=":
            return 1.0 if a == b else 0.0
        if op in ("<>", "#", "><"):
            return 1.0 if a != b else 0.0
        if op == "<":
            return 1.0 if a < b else 0.0
        if op == ">":
            return 1.0 if a > b else 0.0
        if op == "<=":
            return 1.0 if a <= b else 0.0
        if op == ">=":
            return 1.0 if a >= b else 0.0
        if op in ("and", "&"):
            return 1.0 if (a and b) else 0.0
        if op in ("or", "|"):
            return 1.0 if (a or b) else 0.0
        if op == "exor":
            return 1.0 if bool(a) != bool(b) else 0.0
        raise ValueError(op)

    def _function(self, name, args, env):
        if name == "_":   # traduction de chaîne : on rend le texte tel quel
            return self.ev(args[0], env) if args else ""
        if name == "bitset":
            vals = [self.ev(a, env) for a in args]
            x, b = int(vals[0]), int(vals[1]) if len(vals) > 1 else 0
            on = vals[2] if len(vals) > 2 else 1
            return float(x | (1 << b) if on else x & ~(1 << b))
        if name in ("addgroup", "subgroup", "isectgroup", "isectlines", "sweepgroup"):
            return self._group_op(name, args, env)
        if name == "get":
            n = int(self.ev(args[0], env)) if args else 0
            out = Multi()
            for _ in range(n):
                out.append(self.put.popleft() if self.put else 0.0)
            return out[0] if len(out) == 1 else out
        if name == "use":
            n = int(self.ev(args[0], env)) if args else 0
            out = Multi(list(self.put)[:n])
            return out[0] if len(out) == 1 else out
        if name == "haskey":
            return 1.0 if args and args[0][0] == "path" and self._path_get(args[0], env, warn=False) is not None \
                and self._haskey(args[0], env) else 0.0
        if name == "removekey":
            if args and args[0][0] == "path":
                parent = self._path_get(("path", args[0][1], args[0][2][:-1]), env, warn=False) \
                    if len(args[0][2]) > 1 else env.get(args[0][1])
                if isinstance(parent, GDict) and args[0][2][-1][0] == "f":
                    parent.pop(args[0][2][-1][1], None)
            return 0.0
        if name in ("vardim1", "vardim2"):
            arr = None
            if args and args[0][0] == "var":
                arr = env.get(args[0][1])
                if arr is None:
                    arr = self.hote.get(args[0][1])
            elif args and args[0][0] == "path":
                arr = self._path_get(args[0], env, warn=False)
            if isinstance(arr, GArray):
                return float(arr.d1 if name == "vardim1" else arr.d2)
            return 0.0
        if name == "rnd":
            # pseudo-aléatoire reproductible : même objet, même résultat
            x = self.ev(args[0], env) if args else 1.0
            return self.rng.random() * x
        if name in ("str", "str2"):
            vals = [self.ev(a, env) for a in args]
            if vals and isinstance(vals[0], str):
                return _gdl_number_format(vals[0], vals[1] if len(vals) > 1 else 0.0)
            if not vals:
                return ""
            x = vals[0]
            frac = int(vals[2]) if len(vals) > 2 else 0
            width = int(vals[1]) if len(vals) > 1 else 0
            try:
                return ("%.*f" % (frac, float(x))).rjust(width)
            except (TypeError, ValueError):
                return str(x)
        if name == "stw":
            # largeur du texte dans le style courant, en mm (approchée : 0,6 x hauteur par caractère)
            t = str(self.ev(args[0], env)) if args else ""
            return float(len(t)) * self.style["size"] * 0.6
        if name == "strlen":
            return float(len(str(self.ev(args[0], env)))) if args else 0.0
        if name == "strstr":
            vals = [self.ev(a, env) for a in args]
            a, b = str(vals[0]), str(vals[1]) if len(vals) > 1 else ""
            if len(vals) > 2 and vals[2]:
                a, b = a.lower(), b.lower()
            return float(a.find(b) + 1)
        if name == "strsub":
            vals = [self.ev(a, env) for a in args]
            t, start = str(vals[0]), int(vals[1]) if len(vals) > 1 else 1
            n = int(vals[2]) if len(vals) > 2 else len(t)
            return t[max(start - 1, 0):max(start - 1, 0) + max(n, 0)]
        if name in ("strtoupper", "strtolower"):
            t = str(self.ev(args[0], env)) if args else ""
            return t.upper() if name == "strtoupper" else t.lower()
        if name == "ind":
            # IND(MATERIAL, "nom") : on garde le nom, que MATERIAL accepte tel quel
            return self.ev(args[1], env) if len(args) > 1 else 0.0
        if name == "ntr":
            fr = getattr(self, "_fr", None)
            return float(len(self.tf) - (fr.tf_base if fr else 0))
        if name == "split":
            return self._split(args, env)
        if name == "request":
            return self._request(args, env)
        if name == "application_query":
            # APPLICATION_QUERY(extension, requête, var1, ...) hors Archicad :
            # le modeleur MEP est réputé absent ; le reste échoue sans alerte.
            vals = [self.ev(x, env) for x in args[:2]]
            if len(vals) == 2 and str(vals[0]).upper() == "MEPMODELER" and str(vals[1]).lower() == "isavailable()":
                for target in args[2:3]:
                    self._assign_var(target, 0.0, env)
                return 1.0
            return 0.0
        if name == "libraryglobal":
            # LIBRARYGLOBAL(objet, paramètre, var) : réglages de la vue (MVO) d'Archicad. Ceux que
            # lisent les macros en 3D reçoivent la valeur par défaut d'Archicad ; le reste échoue.
            vals = [self.ev(x, env) for x in args[:2]]
            cle = tuple(str(v).lower() for v in vals)
            if cle in LIBRARY_GLOBALS and len(args) > 2:
                self._assign_var(args[2], LIBRARY_GLOBALS[cle], env)
                return 1.0
            if len(cle) == 2 and len(args) > 2 and cle[0].startswith("frasui_"):
                # Bibliothèque FRA-SUI : pièces visibles, stylos... La valeur est celle enregistrée
                # dans l'objet de réglages. Sans elle, toutes les menuiseries sont masquées.
                reglages = self.lib.find(cle[0])
                if reglages is not None and cle[1] in reglages.params.defaults:
                    self._assign_var(args[2], copy.deepcopy(reglages.params.defaults[cle[1]]), env)
                    return 1.0
            return 0.0
        if name == "initaddonscope":
            vals = [self.ev(a, env) for a in args[:1]]
            if vals and str(vals[0]).lower() == "polyoperations":
                self.addons = getattr(self, "addons", {})
                ch = float(len(self.addons) + 1)
                self.addons[ch] = PolyOps()
                return ch
            return 0.0
        if name == "callfunction":
            vals = [self.ev(a, env) for a in args[:3]]
            ext = getattr(self, "addons", {}).get(vals[0]) if vals else None
            if ext is None or len(vals) < 3:
                return 0.0
            res, sorties = ext.appeler(str(vals[1]), vals[2])
            for target, v in zip(args[3:], sorties):
                if isinstance(v, list):
                    v = garray_of(v) if v else GArray()
                self._assign_var(target, v, env)
            return res
        if name in FUNCS:
            vals = [self.ev(a, env) for a in args]
            try:
                return float(FUNCS[name](*vals))
            except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                return 0.0
        self.warn("functions", name)
        return 0.0

    def _haskey(self, n, env):
        parent = env.get(n[1]) if len(n[2]) == 1 else self._path_get(("path", n[1], n[2][:-1]), env, warn=False)
        last = n[2][-1]
        if last[0] == "f":
            return isinstance(parent, GDict) and last[1] in parent
        return isinstance(parent, GArray) and parent.key([self.ev(i, env) for i in last[1]]) in parent.data

    def _path_get(self, n, env, warn=True):
        cur = env.get(n[1])
        for op in n[2]:
            if op[0] == "i":
                cur = cur.get([self.ev(i, env) for i in op[1]], None) if isinstance(cur, GArray) else None
            else:
                cur = cur.get(op[1]) if isinstance(cur, GDict) else None
            if cur is None:
                if warn:
                    self.warn("variables", n[1] + "".join("[]" if o[0] == "i" else "." + o[1] for o in n[2]))
                return 0.0
        return cur

    def _path_set(self, name, ops, value, env):
        """Affecte value au chemin name[ops], en créant tableaux et dictionnaires manquants."""
        if isinstance(value, (GArray, GDict)):
            value = copy.deepcopy(value)
        if not ops:
            env[name] = value
            return
        def make(op):
            return GArray() if op[0] == "i" else GDict()
        if not isinstance(env.get(name), GArray if ops[0][0] == "i" else GDict):
            env[name] = make(ops[0])
        cur = env[name]
        for j, op in enumerate(ops):
            last = j == len(ops) - 1
            if op[0] == "i":
                key = op[1]
                child = cur.get(key, None)
                if last:
                    cur.set(key, value)
                    return
                want = GArray if ops[j + 1][0] == "i" else GDict
                if not isinstance(child, want):
                    child = make(ops[j + 1])
                    cur.set(key, child)
            else:
                key = op[1]
                child = cur.get(key)
                if last:
                    cur[key] = value
                    return
                want = GArray if ops[j + 1][0] == "i" else GDict
                if not isinstance(child, want):
                    child = make(ops[j + 1])
                    cur[key] = child
            cur = child

    def _assign_var(self, node, value, env):
        if node and node[0] == "var":
            env[node[1]] = value
        elif node and node[0] == "idx":
            arr = env.get(node[1])
            if not isinstance(arr, GArray):
                arr = env[node[1]] = GArray()
            arr.set([self.ev(i, env) for i in node[2]], value)
        elif node and node[0] == "path":
            ops = [("i", [self.ev(i, env) for i in o[1]]) if o[0] == "i" else o for o in node[2]]
            self._path_set(node[1], ops, value, env)

    def _split(self, args, env):
        """SPLIT(chaîne, format, var1, ...) : %n nombre, %s mot ; rend le nombre de valeurs lues."""
        if len(args) < 2:
            return 0.0
        text, fmt = str(self.ev(args[0], env)), str(self.ev(args[1], env))
        pos, n = 0, 0
        specs = re.findall(r"%(n|s)", fmt)
        for k, (spec, target) in enumerate(zip(specs, args[2:])):
            if spec == "s" and k + 1 < len(specs) and specs[k + 1] == "n":
                # mot suivi d'un nombre : il s'arrête au nombre (« %.2m » -> « %. », 2, « m »)
                m = re.compile(r"\s*(\S+?)(?=[-+]?\d|\s|$)").match(text, pos)
                if not m:
                    break
                self._assign_var(target, m.group(1), env)
            elif spec == "n":
                m = re.compile(r"\s*([-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?)").match(text, pos)
                if not m:
                    break
                self._assign_var(target, float(m.group(1)), env)
            else:
                m = re.compile(r"\s*(\S+)").match(text, pos)
                if not m:
                    break
                self._assign_var(target, m.group(1), env)
            pos, n = m.end(), n + 1
        return float(n)

    def _request(self, args, env):
        """REQUEST hors Archicad : quelques réponses utiles, sinon échec (0), sans alerte."""
        if not args:
            return 0.0
        q = str(self.ev(args[0], env)).lower()
        vals = REQUESTS.get(q)
        if not vals:
            return 0.0
        for v, target in zip(vals, args[2:]):
            self._assign_var(target, v, env)
        return float(len(vals))

    def _args(self, s, start=1):
        if s.cache is None:
            s.cache = Parser(s.toks, start).arglist()
        return s.cache

    def values(self, asts, env):
        out = []
        for a in asts:
            v = self.ev(a, env)
            if isinstance(v, Multi):
                out.extend(v)
            else:
                out.append(v)
        return out

    def _expr(self, s, start=1):
        """Expression de l'instruction, analysée une seule fois."""
        if s.cache is None:
            s.cache = Parser(s.toks, start).expr()
        return s.cache

    @staticmethod
    def _si_en_ligne(s):
        """IF condition THEN instruction [ELSE instruction], sur une ligne -> (condition, si vrai, si faux) ;
        chaque partie : None, ("saut", étiquette) ou ("faire", instruction)."""
        p = Parser(s.toks, 1)
        cond = p.expr()
        p.accept("ID", "then")
        reste = s.toks[p.i:]
        k = next((i for i, t in enumerate(reste) if t.type == "ID" and t.value == "else"), None)

        def partie(toks):
            if not toks:
                return None
            if len(toks) == 1 and toks[0].type == "NUM":
                return ("saut", Script.label_key(toks[0].value))
            return ("faire", Stmt(toks))
        return cond, partie(reste if k is None else reste[:k]), partie([] if k is None else reste[k + 1:])

    # -- exécution d'une instruction ------------------------------------------
    def _exec(self, s, fr):
        env, k = fr.env, s.kind
        if k == "label" or k == "endif" or k == "repeat" or k == "do":
            return
        if k == "assign":
            return self._assign(s, env)
        if k == "if_block":
            if not self.ev(self._expr(s), env):
                fr.pc = (s.jump + 1) if s.jump is not None else len(fr.script.stmts)
            return
        if k == "else":
            fr.pc = (s.jump + 1) if s.jump is not None else len(fr.script.stmts)
            return
        if k == "if_single":
            if s.cache is None:
                s.cache = self._si_en_ligne(s)
            cond, vrai, faux = s.cache
            suite = vrai if self.ev(cond, env) else faux
            if suite is None:
                return
            if suite[0] == "saut":
                fr.pc = fr.script.labels.get(suite[1], len(fr.script.stmts))
                return
            return self._exec(suite[1], fr)
        if k == "for":
            return self._for(s, fr)
        if k == "next":
            if not fr.loops:
                return
            var, end, step, body = fr.loops[-1]
            env[var] = env.get(var, 0.0) + step
            if (step > 0 and env[var] <= end + 1e-12) or (step < 0 and env[var] >= end - 1e-12):
                fr.pc = body
            else:
                fr.loops.pop()
            return
        if k == "while":
            if not self.ev(self._expr(s), env):
                fr.pc = (s.jump + 1) if s.jump is not None else len(fr.script.stmts)
            return
        if k == "endwhile":
            if s.jump is not None:
                fr.pc = s.jump
            return
        if k == "dowhile":
            if self.ev(self._expr(s), env) and s.jump is not None:
                fr.pc = s.jump + 1
            return
        if k == "until":
            if not self.ev(self._expr(s), env) and s.jump is not None:
                fr.pc = s.jump + 1
            return
        if k in ("gosub", "goto"):
            target = self.ev(self._expr(s), env)
            key = Script.label_key(target)
            if key not in fr.script.labels:
                self.scene.report["errors"].append("%s : étiquette absente %s" % (fr.part, key))
                return
            if k == "gosub":
                fr.calls.append(fr.pc)
            fr.pc = fr.script.labels[key]
            return
        if k == "return":
            if fr.calls:
                fr.pc = fr.calls.pop()
            else:
                raise StopScript()
            return
        if k == "end":
            # END v1, v2... : une macro renvoie ses valeurs à returned_parameters, dans l'ordre
            # Une variable jamais affectée (non résolue chez nous) renvoie None : l'appelant garde sa valeur.
            if len(s.toks) > 1:
                ret = []
                for a in self._args(s):
                    if a[0] == "var" and a[1] not in env and a[1] not in GLOBALS and not a[1].startswith("glob_"):
                        ret.append(None)
                    else:
                        ret.extend(self.values([a], env))
                self._ret = ret
            raise StopScript()
        if k == "del":
            return self._del(s, fr)
        if k == "dim":
            return self._dim(s, env)
        if k == "parameters":
            return self._param_stmt(s, env)
        if k == "call":
            if getattr(self, "_ui_mode", False):
                return
            return self._call(s, fr)
        if s.name in ("values", "hideparameter"):
            return self._values(s, fr)
        return self._command(s, fr)

    def _segments(self, toks, start):
        segs, cur, depth = [], [], 0
        for t in toks[start:]:
            if t.type == "OP" and t.value in ("[", "("):
                depth += 1
            elif t.type == "OP" and t.value in ("]", ")"):
                depth -= 1
            if t.type == "OP" and t.value == "," and depth == 0:
                segs.append(cur)
                cur = []
            else:
                cur.append(t)
        if cur:
            segs.append(cur)
        return segs

    def _values(self, s, fr):
        if not hasattr(self, "lists"):
            return
        env, toks = fr.env, s.toks
        segs = self._segments(toks, 1)
        if s.name == "hideparameter":
            for seg in segs:
                for t in seg:
                    if t.type == "STR":
                        self.hidden.add(t.value.lower())
            return
        if not segs or not segs[0] or segs[0][0].type != "STR":
            return
        # « values "nom" v1, v2 » : le nom et la première valeur partagent le 1er segment
        first = segs[0]
        name = first[0].value.lower()
        segs = ([first[1:]] if len(first) > 1 else []) + segs[1:]
        entry = {"choices": [], "labels": [], "range": None}
        pairs = (s.toks[0].variant or 1) >= 2
        vals = []
        for seg in segs:
            if not seg:
                continue
            if seg[0].type == "ID" and seg[0].value == "custom":
                entry["custom"] = True
                continue
            if seg[0].type == "ID" and seg[0].value == "range":
                inner = [t for t in seg[1:] if not (t.type == "ID" and t.value == "step")]
                lo = hi = None
                body = inner[1:-1]
                parts, cur = [], []
                for t in body:
                    if t.type == "OP" and t.value == ",":
                        parts.append(cur); cur = []
                    else:
                        cur.append(t)
                parts.append(cur)
                try:
                    if parts and parts[0]:
                        lo = self.ev(Parser(parts[0]).expr(), env)
                    if len(parts) > 1 and parts[1]:
                        hi = self.ev(Parser(parts[1]).expr(), env)
                except Exception:
                    pass
                entry["range"] = (lo, hi)
                continue
            try:
                v = self.ev(Parser(seg).expr(), env)
            except Exception:
                continue
            if isinstance(v, GArray):
                vals.extend(v.data[k] for k in sorted(v.data))
            elif isinstance(v, Multi):
                vals.extend(v)
            else:
                vals.append(v)
        if pairs:
            entry["choices"] = vals[0::2]
            entry["labels"] = [str(x) for x in vals[1::2]]
        else:
            entry["choices"] = vals
            entry["labels"] = [str(x) for x in vals]
        self.lists[name] = entry

    def _assign(self, s, env):
        if s.cache is None:
            p = Parser(s.toks, 1)
            chemin = p.suffixes()
            p.accept("OP", "=")
            s.cache = (chemin, p.expr())
        chemin, expr = s.cache
        ops = [("i", [self.ev(i, env) for i in o[1]]) if o[0] == "i" else o for o in chemin]
        self._path_set(s.toks[0].value, ops, self.ev(expr, env), env)

    def _dim(self, s, env):
        p = Parser(s.toks, 1)
        while p.peek() is not None:
            tok = p.peek()
            if tok.type != "ID":
                p.i += 1
                continue
            p.i += 1
            dims = []
            while p.accept("OP", "["):
                if not p.accept("OP", "]"):
                    dims.append(int(self.ev(p.expr(), env)))
                    p.accept("OP", "]")
            env[tok.value] = GArray(dims[0] if dims else 0, dims[1] if len(dims) > 1 else 0)
            p.accept("OP", ",")

    def _for(self, s, fr):
        env = fr.env
        var = s.toks[1].value
        p = Parser(s.toks, 3)
        start = self.ev(p.expr(), env)
        p.accept("ID", "to")
        end = self.ev(p.expr(), env)
        step = 1.0
        if p.accept("ID", "step"):
            step = self.ev(p.expr(), env)
        env[var] = start
        if step == 0 or (step > 0 and start > end) or (step < 0 and start < end):
            fr.pc = (s.jump + 1) if s.jump is not None else len(fr.script.stmts)
            return
        fr.loops.append((var, end, step, fr.pc))

    def _del(self, s, fr):
        toks = s.toks
        if len(toks) > 1 and toks[1].type == "ID" and toks[1].value == "top":
            self._unwind(fr)
            return
        n = int(self.ev(Parser(toks, 1).expr(), fr.env)) if len(toks) > 1 else 1
        for _ in range(n):
            if len(self.tf) > fr.tf_base:
                self.m = self.tf.pop()

    def _param_stmt(self, s, env):
        if getattr(self, "_mode_params", False):
            return self._param_objet(s, env)
        p = Parser(s.toks, 1)
        while p.peek() is not None:
            tok = p.peek()
            if tok.type == "ID" and tok.value == "all":
                p.i += 1
                p.accept("OP", ",")
                continue
            if tok.type == "ID" and p.i + 1 < len(s.toks) and s.toks[p.i + 1].value == "=":
                p.i += 2
                env[tok.value] = self.ev(p.expr(), env)
                p.accept("OP", ",")
            else:
                p.i += 1

    def _param_objet(self, s, env):
        # PARAMETERS nom = v, tableau[i][j] = v... : change la variable et le paramètre de l'objet posé
        for seg in self._segments(s.toks, 1):
            if len(seg) < 3 or seg[0].type != "ID":
                continue
            p = Parser(seg, 1)
            ops = [("i", [self.ev(i, env) for i in o[1]]) if o[0] == "i" else o for o in p.suffixes()]
            if not p.accept("OP", "=") or any(o[0] != "i" for o in ops):
                continue
            val = self.ev(p.expr(), env)
            self._path_set(seg[0].value, ops, val, env)
            self.modifs.append((seg[0].value, ops, val))

    # -- appel de macro --------------------------------------------------------
    def _call(self, s, fr):
        env = fr.env
        p = Parser(s.toks, 1)
        name = self.ev(p.expr(), env)
        part = self.lib.find(str(name))
        if part is None:
            self.warn("macros", str(name))
            return
        if self.depth >= MAX_DEPTH:
            self.scene.report["errors"].append("profondeur de macros excessive (%s)" % name)
            return
        menv = self._new_env(part)
        p.accept("ID", "parameters")
        returned = []
        while p.peek() is not None:
            tok = p.peek()
            if tok.type == "ID" and tok.value == "all":
                p.i += 1
                for key in list(menv):
                    if key in env:
                        val = env[key]
                        menv[key] = copy.deepcopy(val) if isinstance(val, (GArray, GDict)) else val
                p.accept("OP", ",")
            elif tok.type == "ID" and tok.value == "returned_parameters":
                p.i += 1
                while p.peek() is not None:
                    t2 = p.peek()
                    p.i += 1
                    if t2.type == "ID":
                        returned.append(t2.value)
            elif tok.type == "ID" and p.i + 1 < len(s.toks) and s.toks[p.i + 1].value == "=":
                p.i += 2
                val = self.ev(p.expr(), env)
                menv[tok.value] = copy.deepcopy(val) if isinstance(val, (GArray, GDict)) else val
                p.accept("OP", ",")
            else:
                p.i += 1
        saved = (self.m, list(self.tf))
        self.depth += 1
        self._ret = None
        try:
            self._run_scripts(part, menv)
        finally:
            self.depth -= 1
            self.m, self.tf = saved
        ret, self._ret = self._ret, None
        if ret is not None:
            for r, v in zip(returned, ret):
                if v is not None:
                    env[r] = _aplatir(v, env.get(r)) if isinstance(v, (GArray, GDict)) else v
            return
        for r in returned:
            if r in menv:
                env[r] = menv[r]

    # -- commandes -----------------------------------------------------------------
    def _push(self, mat):
        self.tf.append(self.m)
        self.m = M.mul(self.m, mat)

    def _emit(self, kind, fr, params=None, contours=None, material=None, matrix=None):
        sh = Shape(kind, self.m if matrix is None else matrix,
                   self.material if material is None else material,
                   self.pen, params, contours, tuple(self.cuts), fr.part)
        if self.gstack:
            # entre GROUP et ENDGROUP : la forme va dans le groupe, pas dans la scène.
            # Les transformations antérieures au GROUP ne s'appliquent pas aux éléments du groupe.
            sh.matrix = M.mul(self.ginv[-1], sh.matrix)
            # seules les découpes ouvertes dans le groupe s'appliquent, ramenées dans son repère
            gi, base = self.ginv[-1], self.gsaved[-1][2]
            sh.cuts = tuple(dict(c, matrix=M.mul(gi, c["matrix"])) for c in self.cuts[base:])
            self.groups[self.gstack[-1]][1].append(sh)
        else:
            self.scene.add(sh)

    # -- groupes solides : GROUP / ENDGROUP / PLACEGROUP / KILLGROUP, ADDGROUP / SUBGROUP / ISECTGROUP
    # Un groupe est un arbre : ("leaf", [formes]) ou ("add" | "sub" | "isect", a, b).
    # Les formes gardent la matrice du moment de leur définition ; PLACEGROUP applique la sienne par-dessus.
    def c_group(self, v, fr, s):
        name = str(v[0]) if v else ""
        self.groups[name] = ("leaf", [])
        self.gstack.append(name)
        self.ginv.append(M.inverse(self.m))
        self.gsaved.append((self.m, list(self.tf), len(self.cuts)))

    def c_endgroup(self, v, fr, s):
        if self.gstack:
            self.gstack.pop()
            self.ginv.pop()
            # les transformations ouvertes dans le groupe ne survivent pas à ENDGROUP
            self.m, self.tf, _n = self.gsaved.pop()

    def c_killgroup(self, v, fr, s):
        for g in v:
            self.groups.pop(str(g), None)

    def c_placegroup(self, v, fr, s):
        tree = self.groups.get(str(v[0])) if v else None
        if tree is not None and not self._gempty(tree):
            self._emit("csg", fr, {"tree": tree})

    def _gempty(self, t):
        if t[0] == "leaf":
            return not t[1]
        if t[0] == "add":
            return self._gempty(t[1]) and self._gempty(t[2])
        return self._gempty(t[1])

    def _group_op(self, name, args, env):
        vals = [self.ev(a, env) for a in args[:2]]
        if name == "isectlines":
            op = None
        else:
            op = {"addgroup": "add", "subgroup": "sub", "isectgroup": "isect"}.get(name)
        empty = ("leaf", [])
        a = self.groups.get(str(vals[0]), empty) if vals else empty
        b = self.groups.get(str(vals[1]), empty) if len(vals) > 1 else empty
        if op is None:          # isectlines / sweepgroup : pas de solide, groupe vide ou inchangé
            tree = a if name == "sweepgroup" else empty
        elif op == "sub" and self._gempty(b) or op == "add" and self._gempty(b):
            tree = a
        elif op == "add" and self._gempty(a):
            tree = b
        else:
            tree = (op, a, b)
        self.gcount += 1
        gid = "#group%d" % self.gcount
        self.groups[gid] = tree
        return gid

    def _triples(self, vals, start, n, stride=3, si=2):
        """(x, y, statut) de n sommets ; stride valeurs par sommet, statut à la position si."""
        flat = vals[start:start + stride * n]
        return [(flat[i], flat[i + 1], flat[i + si]) for i in range(0, len(flat) - stride + 1, stride)]

    def _command(self, s, fr):
        name = s.name
        env = fr.env
        if name is None:
            return
        if name in ("define", "set"):
            t1 = s.toks[1] if len(s.toks) > 1 else None
            if (name == "define" and t1 is not None and t1.type == "ID" and t1.value == "material"
                    and len(s.toks) > 2 and s.toks[2].type == "STR"):
                # DEFINE MATERIAL "nom" … : le nom sert ensuite sans guillemets (MATERIAL nom)
                nom = s.toks[2].value
                if nom.lower() not in env:
                    env[nom.lower()] = nom
                return
            if t1 is not None and t1.type == "ID" and t1.value == "style":
                # le nom du style n'est pas toujours suivi d'une virgule : on le lit à part
                t2 = s.toks[2] if len(s.toks) > 2 else None
                if t2 is not None and t2.type == "STR":
                    deb = 4 if len(s.toks) > 3 and s.toks[3].type == "OP" and s.toks[3].value == "," else 3
                    vals = [t2.value] + (self.values(self._args(s, deb), env) if len(s.toks) > deb else [])
                else:
                    vals = self.values(self._args(s, 2), env)
                if name == "define" and vals:
                    # DEFINE STYLE nom police, taille (mm), ancrage, style
                    self.styles[str(vals[0])] = {"font": str(vals[1]) if len(vals) > 1 else "Arial",
                                                 "size": float(vals[2]) if len(vals) > 2 else 3.0,
                                                 "anchor": int(vals[3]) if len(vals) > 3 else 1}
                elif name == "set" and vals:
                    self.style = self.styles.get(str(vals[0]), self.style)
            return
        if name == "preparefunction":
            # PREPAREFUNCTION canal, fonction, paramètre, valeurs… : extension PolyOperations
            vals = self.values(self._args(s), env)
            ext = getattr(self, "addons", {}).get(vals[0]) if vals else None
            if ext is not None and len(vals) >= 3:
                ext.preparer(str(vals[1]), vals[2], vals[3:])
            return
        if name in ("wallhole", "wallniche") and not getattr(self, "_mode2d", False):
            return self._trou(name, s, env)
        if name in IGNORED:
            # commande sans objet hors Archicad (WALLHOLE, POLY2_…) : ses GET / USE vident quand même
            # le tampon PUT, sinon les valeurs restantes décalent les prismes suivants
            if any(t.type == "ID" and t.value == "get" for t in s.toks):
                try:
                    self.values(self._args(s), env)
                except Exception:
                    pass
            return
        if name == "dict":
            return self._cmd_dict(s, fr)
        handler = getattr(self, "c_" + name.replace("{", "_"), None)
        if handler is None:
            self.warn("commands", name)
            return
        vals = self.values(self._args(s), env)
        handler(vals, fr, s)

    # transformations
    def c_add(self, v, fr, s):
        self._push(M.translate(*(list(v) + [0, 0, 0])[:3]))

    def c_addx(self, v, fr, s):
        self._push(M.translate(v[0], 0, 0))

    def c_addy(self, v, fr, s):
        self._push(M.translate(0, v[0], 0))

    def c_addz(self, v, fr, s):
        self._push(M.translate(0, 0, v[0]))

    def c_mul(self, v, fr, s):
        self._push(M.scale(*(list(v) + [1, 1, 1])[:3]))

    def c_mulx(self, v, fr, s):
        self._push(M.scale(v[0], 1, 1))

    def c_muly(self, v, fr, s):
        self._push(M.scale(1, v[0], 1))

    def c_mulz(self, v, fr, s):
        self._push(M.scale(1, 1, v[0]))

    def c_rotx(self, v, fr, s):
        self._push(M.rotx(v[0]))

    def c_roty(self, v, fr, s):
        self._push(M.roty(v[0]))

    def c_rotz(self, v, fr, s):
        self._push(M.rotz(v[0]))

    def c_xform(self, v, fr, s):
        self._push(M.xform(v))

    # transformations 2D (script 2D : poignées HOTSPOT2)
    def c_add2(self, v, fr, s):
        self._push(M.translate(*(list(v) + [0, 0])[:2] + [0]))

    def c_rot2(self, v, fr, s):
        self._push(M.rotz(v[0]))

    def c_mul2(self, v, fr, s):
        self._push(M.scale(*(list(v) + [1, 1])[:2] + [1]))

    # poignées : HOTSPOT x, y, z [, unID [, paramReference, flags [, displayParam]]]
    def _hotspot(self, s, fr, v, pos, n):
        args = self._args(s)
        def nom(i):
            if len(args) > i and args[i][0] in ("var", "idx", "path"):
                return args[i][1]
            return None
        h = {"pos": M.apply(self.m, pos), "id": v[n] if len(v) > n else None,
             "param": nom(n + 1), "flags": int(v[n + 2]) if len(v) > n + 2 else 0,
             "display": nom(n + 3), "plan": n == 2, "src": fr.part}
        if h["param"] and len(args) > n + 1 and args[n + 1][0] == "idx":
            h["index"] = [self.ev(i, fr.env) for i in args[n + 1][2]]
        # repère local de l'objet : sert aux poignées d'angle (axe Z courant)
        h["axez"] = (self.m[2], self.m[6], self.m[10])
        self.scene.hotspots.append(h)

    def c_hotspot(self, v, fr, s):
        self._hotspot(s, fr, v, tuple((list(v) + [0, 0, 0])[:3]), 3)

    def c_hotspot2(self, v, fr, s):
        self._hotspot(s, fr, v, tuple((list(v) + [0, 0])[:2]) + (0.0,), 2)

    # attributs
    def c_material(self, v, fr, s):
        self.material = v[0] if v else 0

    def c_pen(self, v, fr, s):
        self.pen = v[0] if v else 1

    def c_resol(self, v, fr, s):
        if v:
            self.resol = max(3, int(round(v[0])))

    def c_put(self, v, fr, s):
        self.put.extend(v)

    # formes simples
    def c_block(self, v, fr, s):
        self._emit("block", fr, {"a": v[0], "b": v[1], "c": v[2]})

    c_brick = c_block

    def c_cylind(self, v, fr, s):
        self._emit("cylind", fr, {"h": v[0], "r": v[1], "resol": self.resol})

    def c_cone(self, v, fr, s):
        v = list(v) + [90, 90]
        self._emit("cone", fr, {"h": v[0], "r1": v[1], "r2": v[2], "a1": v[3], "a2": v[4],
                                "resol": self.resol})

    def c_sphere(self, v, fr, s):
        self._emit("sphere", fr, {"r": v[0], "resol": self.resol})

    def c_ellips(self, v, fr, s):
        self._emit("ellips", fr, {"h": v[0], "r": v[1], "resol": self.resol})

    # trou du mur
    def _trou(self, nom, s, env):
        """WALLHOLE n, statut, x, y, masque... [, rx, ry, rz] : traverse tout le mur ;
        WALLNICHE n, méthode, statut, rx, ry, rz, d, x, y, masque... : part du plan z = 0 dans la
        direction (rx, ry, rz), sur la profondeur d (0 : sans fin, à l'opposé). Voir Scene.ouvertures."""
        try:
            v = self.values(self._args(s), env)
            n = int(round(v[0]))
            debut = 2 if nom == "wallhole" else 7
            tr = self._triples(v, debut, n)
            contours = contours_from_status(tr, self.resol)
            if nom == "wallhole":
                self.scene.trous.append({"contours": contours, "matrix": self.m, "dir": None, "d": 0.0})
            else:
                self.scene.trous.append({"contours": contours, "matrix": self.m,
                                         "dir": tuple(float(x) for x in v[3:6]), "d": float(v[6])})
        except Exception:
            self.warn("commands", nom)

    # prismes
    def _prism(self, v, fr, s, offset, kind, with_status, mats=None, stride=3, si=2):
        n = int(round(v[offset]))
        h = v[offset + 1]
        if with_status:
            tr = self._triples(v, offset + 2, n, stride, si)
        else:
            flat = v[offset + 2:offset + 2 + 2 * n]
            tr = [(flat[i], flat[i + 1], 15) for i in range(0, len(flat) - 1, 2)]
        cont = contours_from_status(tr, self.resol, lambda t: self.warn("commands", "statut:" + t))
        self._emit(kind, fr, {"h": h, "n": n}, cont, mats)

    def c_prism_(self, v, fr, s):
        self._prism(v, fr, s, 0, "prism", True)

    def c_prism(self, v, fr, s):
        self._prism(v, fr, s, 0, "prism", False)

    def c_hprism_(self, v, fr, s):
        # HPRISM_ top, bottom, side, hill, n, thk, angle, hill_height, status, x1, y1, s1, ...
        # (chanfrein du dessus ignoré : prisme droit d'épaisseur thk)
        n, h = int(round(v[4])), v[5]
        tr = self._triples(v, 9, n)
        cont = contours_from_status(tr, self.resol, lambda t: self.warn("commands", "statut:" + t))
        self._emit("prism", fr, {"h": h, "n": n, "approx": "hprism"}, cont)

    def c_cprism_(self, v, fr, s):
        # CPRISM_{2} : sommets (x, y, angle, statut, matériau) ; {3} et {4} : masque avant n
        var = s.toks[0].variant or 1
        if var >= 2:
            self._prism(v, fr, s, 4 if var >= 3 else 3, "cprism", True, v[2] if len(v) > 2 else None, 5, 3)
            return
        self._prism(v, fr, s, 3, "cprism", True, v[2] if len(v) > 2 else None)

    def c_cprism(self, v, fr, s):
        self._prism(v, fr, s, 3, "cprism", False, v[2] if len(v) > 2 else None)

    def c_extrude(self, v, fr, s):
        n = int(round(v[0]))
        tr = self._triples(v, 5, n)
        cont = contours_from_status(tr, self.resol)
        self._emit("extrude", fr, {"vec": (v[1], v[2], v[3]), "mask": v[4]}, cont)

    def c_revolve(self, v, fr, s):
        n = int(round(v[0]))
        if (s.toks[0].variant or 1) >= 2:
            # REVOLVE{2} n, angle de départ, angle, masque, matériau, puis 4 valeurs par point (x, y, statut, matériau)
            flat = v[5:5 + 4 * n]
            tr = [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 3, 4)]
            start, alpha, mask = v[1], v[2], v[3]
        else:
            tr = self._triples(v, 3, n)
            start, alpha, mask = 0.0, v[1], v[2]
        cont = contours_from_status(tr, self.resol)
        self._emit("revolve", fr, {"alpha": alpha, "start": start, "mask": mask, "resol": self.resol}, cont)

    def c_tube(self, v, fr, s):
        k = 3
        if (s.toks[0].variant or 1) >= 2:
            # TUBE{2} : matériaux du dessus, du dessous et de la coupe en tête,
            # puis points de section à 4 valeurs (u, w, statut, matériau de l'arête)
            v, k = v[3:], 4
        n, m = int(round(v[0])), int(round(v[1]))
        sec = v[3:3 + k * n]
        tr = [tuple(sec[i:i + 3]) for i in range(0, len(sec) - k + 1, k)]
        cont = contours_from_status(tr, self.resol)
        flat = v[3 + k * n:3 + k * n + 4 * m]
        path = [tuple(flat[i:i + 4]) for i in range(0, len(flat) - 3, 4)]
        self._emit("tube", fr, {"path": path, "mask": v[2], "resol": self.resol}, cont)

    # maillages
    def c_vert(self, v, fr, s):
        # GDL applique la transformation courante au moment où le sommet est défini
        self.mesh["v"].append(M.apply(self.m, (v[0], v[1], v[2])))

    def c_edge(self, v, fr, s):
        self.mesh["e"].append((int(v[0]), int(v[1])))

    def c_pgon(self, v, fr, s):
        n = int(round(v[0]))
        self.mesh["p"].append([int(x) for x in v[3:3 + n]])

    def c_body(self, v, fr, s):
        mesh, self.mesh = self.mesh, {"v": [], "e": [], "p": []}
        polys = []
        for edges in mesh["p"]:
            ring = []
            for e in edges:
                if e == 0 or abs(e) > len(mesh["e"]):
                    continue
                a, b = mesh["e"][abs(e) - 1]
                ring.append(a if e > 0 else b)
            if len(ring) >= 3:
                polys.append(ring)
        if polys:
            self._emit("body", fr, {"vertices": mesh["v"], "polygons": polys}, matrix=M.IDENTITY)

    # -- corps construits directement (lot B) ---------------------------------
    def _body(self, fr, verts, polys):
        """Corps maillé : sommets locaux transformés maintenant, polygones indexés à partir de 1."""
        if verts and polys:
            self._emit("body", fr, {"vertices": [M.apply(self.m, q) for q in verts], "polygons": polys},
                       matrix=M.IDENTITY)

    def c_binary(self, v, fr, s):
        # BINARY mode, section[, corps] : maillage enregistré dans binaries/binary3d.bin de l'objet (mode 0).
        # Sans 3e valeur, tous les corps ; sinon le corps n° (Chaise design 5 : 1 assise, 2 piètement).
        if v and int(v[0]) != 0:
            self.warn("commands", "binary")
            return
        dossier = getattr(fr, "dossier", None)
        tous = binaire.corps(dossier) if dossier else []
        if not tous:
            self.warn("commands", "binary")
            return
        choix = int(round(v[2])) if len(v) > 2 else 0
        for i, (verts, polys) in enumerate(tous):
            if choix in (0, i + 1):
                self._body(fr, verts, polys)

    def c_pyramid(self, v, fr, s):
        # PYRAMID n, h, mask, x1, y1, s1, ... : base polygonale en z = 0, sommet en (0, 0, h)
        n, h = int(round(v[0])), v[1]
        base = [(x, y, 0.0) for (x, y, _s) in self._triples(v, 3, n)]
        if len(base) > 1 and abs(base[0][0] - base[-1][0]) < 1e-9 and abs(base[0][1] - base[-1][1]) < 1e-9:
            base = base[:-1]
        k = len(base)
        if k < 3:
            return
        verts = base + [(0.0, 0.0, h)]
        polys = [list(range(k, 0, -1))] + [[i + 1, (i + 1) % k + 1, k + 1] for i in range(k)]
        self._body(fr, verts, polys)

    def c_mesh(self, v, fr, s):
        # MESH a, b, m, n, mask, z11, ..., zmn : grille a x b de m x n cotes, fermée jusqu'à z = 0 si mask
        a, b, m, n, mask = v[0], v[1], int(round(v[2])), int(round(v[3])), int(v[4])
        zs = list(v[5:5 + m * n]) + [0.0] * max(0, m * n - len(v[5:]))
        if m < 2 or n < 2:
            return
        idx = lambda i, j: j * m + i + 1  # i le long de x (m points), j le long de y (n points)
        verts = [(a * i / (m - 1), b * j / (n - 1), zs[j * m + i]) for j in range(n) for i in range(m)]
        polys = [[idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]
                 for j in range(n - 1) for i in range(m - 1)]
        if mask:
            off = len(verts)
            verts += [(x, y, 0.0) for (x, y, _z) in verts]
            low = lambda i, j: off + idx(i, j)
            polys += [[low(i, j + 1), low(i + 1, j + 1), low(i + 1, j), low(i, j)]
                      for j in range(n - 1) for i in range(m - 1)]
            ring = [(i, 0) for i in range(m - 1)] + [(m - 1, j) for j in range(n - 1)] + \
                   [(i, n - 1) for i in range(m - 1, 0, -1)] + [(0, j) for j in range(n - 1, 0, -1)]
            for q, (i, j) in enumerate(ring):
                i2, j2 = ring[(q + 1) % len(ring)]
                polys.append([idx(i, j), low(i, j), low(i2, j2), idx(i2, j2)])
        self._body(fr, verts, polys)

    def c_text(self, v, fr, s):
        # TEXT d, 0, texte : texte 3D dans le plan XY, épaisseur d selon z, dans le style courant
        if len(v) < 3:
            return
        t = v[2] if isinstance(v[2], str) else ('%g' % v[2])
        if not t.strip():
            return
        st = self.style
        h = st["size"] / 1000.0
        self._emit("text", fr, {"text": t, "height": h, "thick": float(v[0] or 0), "font": st["font"],
                                "anchor": st["anchor"], "width": len(t) * h * 0.6})

    def c_mass(self, v, fr, s):
        # MASS mat_haut, mat_bas, mat_côtés, n, m, mask, h, x1, y1, z1, s1, ... (n points du contour,
        # puis m points intérieurs) : surface libre (outil Maillage d'Archicad). Dessus triangulé en plan,
        # dessous plan en z = h si mask & 1, jupe de côté si mask & 4. Les trous (s = -1) sont ignorés.
        n, m, mask, h = int(round(v[3])), int(round(v[4])), int(v[5]), v[6]
        pts = [tuple(v[7 + 4 * i:11 + 4 * i]) for i in range(n + m)]
        pts = [q for q in pts if len(q) == 4]
        contour = []
        for q in pts[:n]:
            contour.append((q[0], q[1], q[2]))
            if q[3] == -1:
                break
        if len(contour) > 1 and abs(contour[0][0] - contour[-1][0]) < 1e-9 and abs(contour[0][1] - contour[-1][1]) < 1e-9:
            contour = contour[:-1]
        k = len(contour)
        if k < 3:
            return
        if _aire2(contour) < 0:
            contour = contour[::-1]
        tris = _oreilles(contour)
        verts = list(contour)
        for q in pts[n:n + m]:  # point intérieur : on coupe le triangle qui le contient
            for t, (a, b, c) in enumerate(tris):
                if _dans_triangle(q, verts[a], verts[b], verts[c]):
                    verts.append((q[0], q[1], q[2]))
                    d = len(verts) - 1
                    tris[t:t + 1] = [(a, b, d), (b, c, d), (c, a, d)]
                    break
        polys = [[a + 1, b + 1, c + 1] for (a, b, c) in tris]
        if mask & 5:
            off = len(verts)
            verts += [(x, y, h) for (x, y, _z) in contour]
            if mask & 1:
                polys.append([off + i for i in range(k, 0, -1)])
            if mask & 4:
                for i in range(k):
                    j = (i + 1) % k
                    polys.append([j + 1, i + 1, off + i + 1, off + j + 1])
        self._body(fr, verts, polys)

    def c_coons(self, v, fr, s):
        # COONS n, m, mask, 4 bords : 1 et 2 opposés (n points), 3 et 4 opposés (m points)
        n, m = int(round(v[0])), int(round(v[1]))
        if n < 2 or m < 2:
            return
        c1 = self._triples(v, 3, n)
        c2 = self._triples(v, 3 + 3 * n, n)
        d1 = self._triples(v, 3 + 6 * n, m)
        d2 = self._triples(v, 3 + 6 * n + 3 * m, m)
        if len(c1) < n or len(c2) < n or len(d1) < m or len(d2) < m:
            return
        dist = lambda p, q: sum((p[i] - q[i]) ** 2 for i in range(3))
        # d1 relie le début de c1 au début de c2, d2 la fin de c1 à la fin de c2 (on réoriente au besoin)
        if dist(d1[0], c1[0]) + dist(d2[0], c1[-1]) > dist(d2[0], c1[0]) + dist(d1[0], c1[-1]):
            d1, d2 = d2, d1
        if dist(d1[0], c1[0]) > dist(d1[-1], c1[0]):
            d1 = d1[::-1]
        if dist(d2[0], c1[-1]) > dist(d2[-1], c1[-1]):
            d2 = d2[::-1]
        P00, P10, P01, P11 = c1[0], c1[-1], c2[0], c2[-1]
        verts = []
        for j in range(m):
            w = j / float(m - 1)
            for i in range(n):
                u = i / float(n - 1)
                verts.append(tuple(
                    (1 - w) * c1[i][k] + w * c2[i][k] + (1 - u) * d1[j][k] + u * d2[j][k]
                    - ((1 - u) * (1 - w) * P00[k] + u * (1 - w) * P10[k] + (1 - u) * w * P01[k] + u * w * P11[k])
                    for k in range(3)))
        idx = lambda i, j: j * n + i + 1
        polys = [[idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]
                 for j in range(m - 1) for i in range(n - 1)]
        self._body(fr, verts, polys)

    # CIRCLE / ARC en 3D : courbes dans le plan xy local
    def c_circle(self, v, fr, s):
        r, k = v[0], max(8, self.resol)
        pts = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), 0.0) for i in range(k)]
        self._emit("pline", fr, {"points": pts, "closed": True})

    def c_arc(self, v, fr, s):
        r, a1, a2 = v[0], math.radians(v[1]), math.radians(v[2])
        if a2 < a1:
            a2 += 2 * math.pi
        k = max(2, int(math.ceil(max(8, self.resol) * (a2 - a1) / (2 * math.pi))))
        pts = [(r * math.cos(a1 + (a2 - a1) * i / k), r * math.sin(a1 + (a2 - a1) * i / k), 0.0) for i in range(k + 1)]
        self._emit("pline", fr, {"points": pts, "closed": False})

    # prismes particuliers (approchés en prisme droit pour l'instant)
    def c_sprism_(self, v, fr, s):
        # SPRISM_{2} : sommets (x, y, statut, matériau) ; {3} et {4} : masque avant n
        var = s.toks[0].variant or 1
        o = 1 if var >= 3 else 0
        n = int(round(v[3 + o]))
        if var >= 2:
            zb, zt, start, stride = v[14 + o], v[8 + o], 16 + o, 4
        else:
            zb, zt, start, stride = 0.0, v[8], 10, 3
        tr = self._triples(v, start, n, stride)
        cont = contours_from_status(tr, self.resol)
        self._push(M.translate(0, 0, zb))
        self._emit("prism", fr, {"h": zt - zb, "n": n, "approx": "sprism"}, cont)
        self.m = self.tf.pop()

    def c_fprism_(self, v, fr, s):
        n = int(round(v[4]))
        tr = self._triples(v, 8, n)
        cont = contours_from_status(tr, self.resol)
        self._emit("prism", fr, {"h": v[5], "n": n, "hill": v[7], "approx": "fprism"}, cont)

    def c_bprism_(self, v, fr, s):
        n = int(round(v[3]))
        tr = self._triples(v, 6, n)
        cont = contours_from_status(tr, self.resol)
        self._emit("prism", fr, {"h": v[4], "n": n, "bend_r": v[5], "approx": "bprism"}, cont)

    # surfaces et lignes
    def c_poly_(self, v, fr, s):
        n = int(round(v[0]))
        cont = contours_from_status(self._triples(v, 1, n), self.resol)
        self._emit("poly", fr, {}, cont)

    def c_poly(self, v, fr, s):
        n = int(round(v[0]))
        flat = v[1:1 + 2 * n]
        self._emit("poly", fr, {}, [[(flat[i], flat[i + 1]) for i in range(0, len(flat) - 1, 2)]])

    def c_plane_(self, v, fr, s):
        n = int(round(v[0]))
        flat = v[1:1 + 4 * n]
        self._emit("plane", fr, {"points": [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 3, 4)]})

    def c_plane(self, v, fr, s):
        n = int(round(v[0]))
        flat = v[1:1 + 3 * n]
        self._emit("plane", fr, {"points": [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 2, 3)]})

    def c_lin_(self, v, fr, s):
        self._emit("line", fr, {"points": [tuple(v[0:3]), tuple(v[3:6])]})

    def c_ruled(self, v, fr, s):
        n = int(round(v[0]))
        flat = v[2:2 + 6 * n]
        pts = [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 2, 3)]
        # RULED n, mask, u1, v1, s1, ..., x1, y1, z1, ... : la 1re courbe est plane (z = 0),
        # son 3e nombre est le statut de l'arête latérale, pas une cote.
        top = [(u, w, 0.0) for (u, w, _s) in pts[:n]]
        self._emit("ruled", fr, {"top": top, "bottom": pts[n:2 * n], "mask": v[1]})

    def c_sweep(self, v, fr, s):
        n, m = int(round(v[0])), int(round(v[1]))
        cont = contours_from_status(self._triples(v, 5, n), self.resol)
        flat = v[5 + 3 * n:5 + 3 * n + 3 * m]
        path = [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 2, 3)]
        self._emit("sweep", fr, {"path": path, "alpha": v[2], "scale": v[3], "mask": v[4]}, cont)

    def c_tubea(self, v, fr, s):
        # Comme TUBE, mais les nœuds n'ont pas d'angle de torsion (x, y, z) ;
        # les sections sont dans les plans bissecteurs, approchés ici par le balayage de TUBE.
        n, m = int(round(v[0])), int(round(v[1]))
        tr = self._triples(v, 3, n)
        cont = contours_from_status(tr, self.resol)
        flat = v[3 + 3 * n:3 + 3 * n + 3 * m]
        path = [tuple(flat[i:i + 3]) + (0.0,) for i in range(0, len(flat) - 2, 3)]
        self._emit("tube", fr, {"path": path, "mask": v[2], "resol": self.resol, "approx": "tubea"}, cont)

    def c_armc(self, v, fr, s):
        # Bras de rayon r2 le long de z, partant d'un tube de rayon r1 dont l'axe passe par l'origine.
        # Approché par un cylindre qui démarre au point le plus bas de l'intersection
        # (h et alpha ne modifient que la forme exacte de la jonction, cachée dans le tube).
        v = list(v) + [0.0] * 6
        r1, r2, l, d = abs(v[0]), abs(v[1]), v[2], abs(v[4])
        z0 = math.sqrt(max(r1 * r1 - (d + r2) ** 2, 0.0))
        if not r2 or l <= z0:
            return
        self._push(M.translate(0, 0, z0))
        self._emit("cylind", fr, {"h": l - z0, "r": r2, "resol": self.resol, "approx": "armc"})
        self.m = self.tf.pop()

    def _cmd_dict(self, s, fr):
        # DICT a, b : déclare des dictionnaires vides
        for t in s.toks[1:]:
            if t.type == "ID":
                fr.env[t.value] = GDict()

    def c_teve(self, v, fr, s):
        # TEVE x, y, z, u, v : sommet avec coordonnées de texture
        self.mesh["v"].append(M.apply(self.m, (v[0], v[1], v[2])))

    def c_base(self, v, fr, s):
        # BASE remet à zéro la numérotation des sommets, arêtes et polygones.
        # Ce qui précède (souvent les 4 sommets de repère de COOR) n'est plus référençable.
        if self.mesh["p"]:
            self.c_body([], fr, s)
        self.mesh = {"v": [], "e": [], "p": []}

    def c_exit(self, v, fr, s):
        if v:
            self._ret = list(v)
        raise StopScript()

    def c_rot(self, v, fr, s):
        # ROT x, y, z, alpha : rotation d'alpha autour de l'axe (x, y, z)
        x, y, z, a = (list(v) + [0.0, 0.0, 1.0, 0.0])[:4]
        n = math.sqrt(x * x + y * y + z * z)
        if n < 1e-12:
            return
        x, y, z = x / n, y / n, z / n
        c, si = math.cos(math.radians(a)), math.sin(math.radians(a))
        t = 1 - c
        self._push((t * x * x + c, t * x * y - si * z, t * x * z + si * y, 0.0,
                    t * x * y + si * z, t * y * y + c, t * y * z - si * x, 0.0,
                    t * x * z - si * y, t * y * z + si * x, t * z * z + c, 0.0,
                    0.0, 0.0, 0.0, 1.0))

    def c_picture(self, v, fr, s):
        # PICTURE image, a, b, masque : l'image n'est pas reprise, on garde son support plan
        a, b = (list(v) + [0.0, 0.0, 0.0])[1:3]
        if a and b:
            self._emit("poly", fr, {"approx": "picture"}, [[(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)]])

    def c_arme(self, v, fr, s):
        # ARME l, r1, r2, h, d : bras de rayon r2 sortant d'un ellipsoïde (r1 horizontal, h vertical)
        v = list(v) + [0.0] * 5
        l, r1, r2, h, d = v[0], abs(v[1]), abs(v[2]), abs(v[3]), abs(v[4])
        q = (d + r2) / r1 if r1 else 1.0
        z0 = h * math.sqrt(max(1.0 - q * q, 0.0))
        if not r2 or l <= z0:
            return
        self._push(M.translate(0, 0, z0))
        self._emit("cylind", fr, {"h": l - z0, "r": r2, "resol": self.resol, "approx": "arme"})
        self.m = self.tf.pop()

    def c_rect(self, v, fr, s):
        a, b = v[0], v[1]
        self._emit("poly", fr, {"approx": "rect"}, [[(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)]])

    def c_elbow(self, v, fr, s):
        self._emit("elbow", fr, {"r1": v[0], "alpha": v[1], "r2": v[2], "resol": self.resol})

    # coupes (portées à l'étape suivante : enregistrées, non appliquées)
    def _cut(self, kind, v, variant=None):
        c = {"kind": kind, "args": list(v), "matrix": self.m, "variant": variant}
        if kind == "cutpoly":
            n = int(round(v[0]))
            flat = v[1:1 + 2 * n]
            c["contour"] = [(flat[i], flat[i + 1]) for i in range(0, len(flat) - 1, 2)]
            rest = v[1 + 2 * n:]
            c["vec"] = tuple(rest[:3]) if len(rest) >= 3 else (0.0, 0.0, 1.0)
            c["extent"] = "infinite"
        elif kind == "cutpolya":
            n = int(round(v[0]))
            tr = self._triples(v, 3, n)
            cs = contours_from_status(tr, self.resol)
            c["contour"] = cs[0] if cs else []
            rest = v[3 + 3 * n:]
            c["vec"] = tuple(rest[:3]) if len(rest) >= 3 else (0.0, 0.0, 1.0)
            c["status"], c["d"] = int(v[1]), v[2]
            c["extent"] = "infinite" if abs(v[2]) < 1e-12 else "semi"
            c["outside"] = bool(int(v[1]) & 4)
        elif kind == "cutform":
            n, method, status = int(round(v[0])), int(v[1]), int(v[2])
            withmat = bool(status & 256)
            step = 4 if withmat else 3
            flat = v[7:7 + step * n]
            pts = [(flat[i], flat[i + 1], flat[i + 2]) for i in range(0, len(flat) - 2, step)]
            cs = contours_from_status(pts, self.resol)
            c["contour"] = cs[0] if cs else []
            c["vec"], c["d"], c["method"] = (v[3], v[4], v[5]), v[6], method
            ext = (status >> 3) & 3
            c["extent"] = {0: "finite", 2: "semi", 3: "infinite"}.get(ext, "infinite")
            c["outside"] = bool(status & 32)
        self.cuts.append(c)

    def c_cutplane(self, v, fr, s):
        self._cut("cutplane", v, s.toks[0].variant)

    def c_cutpoly(self, v, fr, s):
        self._cut("cutpoly", v)

    def c_cutpolya(self, v, fr, s):
        self._cut("cutpolya", v)

    def c_cutform(self, v, fr, s):
        self._cut("cutform", v)

    def c_cutshape(self, v, fr, s):
        self._cut("cutshape", v)

    def c_cutend(self, v, fr, s):
        if self.cuts:
            self.cuts.pop()


def _aire2(c):
    return sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c)))


def _dans_triangle(p, a, b, c):
    def cote(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = cote(p, a, b), cote(p, b, c), cote(p, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def _oreilles(c):
    """Triangulation par oreilles d'un polygone simple anti-horaire (plan XY) : indices des triangles."""
    idx = list(range(len(c)))
    tris = []
    garde = 0
    while len(idx) > 3 and garde < 10000:
        garde += 1
        coupe = False
        for i in range(len(idx)):
            a, b, d = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            pa, pb, pd = c[a], c[b], c[d]
            if (pb[0] - pa[0]) * (pd[1] - pa[1]) - (pb[1] - pa[1]) * (pd[0] - pa[0]) <= 1e-15:
                continue
            if any(_dans_triangle(c[j], pa, pb, pd) for j in idx if j not in (a, b, d)):
                continue
            tris.append((a, b, d))
            idx.pop(i)
            coupe = True
            break
        if not coupe:  # polygone dégénéré : éventail sur ce qui reste
            break
    for i in range(1, len(idx) - 1):
        tris.append((idx[0], idx[i], idx[i + 1]))
    return tris
