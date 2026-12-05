# -*- coding: utf-8 -*-
"""Analyse lexicale d'un script GDL, ligne par ligne."""
from __future__ import division, print_function, absolute_import
import re


class Token(object):
    __slots__ = ("type", "value", "variant")

    def __init__(self, type_, value, variant=None):
        self.type, self.value, self.variant = type_, value, variant

    def __repr__(self):
        return "%s(%r)" % (self.type, self.value)


_NUM = re.compile(r"(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
# Notation impériale : 2"  1/4"  9 7/8"  3'  1'6"  8'-5/8"  2'-3 1/2"
# Le suffixe « " » porte sur toute la fraction : 1/4" = (1/4) pouce, pas 1 / (4 pouces).
_D = r"(?:\d+(?:\.\d*)?|\.\d+)"
_INCH = r"(?:(?P<{0}w>%s)\s+(?P<{0}n>%s)\s*/\s*(?P<{0}d>%s)|(?P<{0}m>%s)\s*/\s*(?P<{0}e>%s)|(?P<{0}s>%s))\"" % ((_D,) * 6)
_IMP = re.compile(r"(?P<ft>%s)'(?:-?%s)?|%s" % (_D, _INCH.format("f"), _INCH.format("i")))


def _inches(m, p):
    if m.group(p + "w") is not None:
        return float(m.group(p + "w")) + float(m.group(p + "n")) / float(m.group(p + "d"))
    if m.group(p + "m") is not None:
        return float(m.group(p + "m")) / float(m.group(p + "e"))
    if m.group(p + "s") is not None:
        return float(m.group(p + "s"))
    return 0.0


# Les points ne font pas partie des identifiants : « a.b[1].c » donne a . b [ 1 ] . c (dictionnaires)
_IDENT = re.compile(r"[A-Za-z_À-ɏ$][A-Za-z0-9_À-ɏ$]*")
_TWO = ("<=", ">=", "<>", "><", "**")
_ONE = "+-*/^()[],=<>#:&|~%\\"


def tokenize_line(line):
    toks, i, n = [], 0, len(line)
    while i < n:
        c = line[i]
        if c in " \t\r﻿\x0c":
            i += 1
        elif c == "!":
            break
        elif c == '"' or c == "`" or c == "'":
            j = line.find(c, i + 1)
            if j < 0:
                j = n
            toks.append(Token("STR", line[i + 1:j]))
            i = j + 1
        elif c.isdigit() or (c == "." and i + 1 < n and line[i + 1].isdigit()):
            m = _IMP.match(line, i)
            if m:
                if m.group("ft") is not None:
                    val = float(m.group("ft")) * 0.3048 + _inches(m, "f") * 0.0254
                else:
                    val = _inches(m, "i") * 0.0254
            else:
                m = _NUM.match(line, i)
                val = float(m.group(0))
            i = m.end()
            toks.append(Token("NUM", val))
        elif c == "." and i + 1 < n and _IDENT.match(line, i + 1):
            toks.append(Token("OP", "."))
            i += 1
        elif _IDENT.match(line, i):
            m = _IDENT.match(line, i)
            i = m.end()
            variant = None
            if i < n and line[i] == "{":
                j = line.find("}", i)
                if j > 0:
                    try:
                        variant = int(line[i + 1:j])
                    except ValueError:
                        variant = None
                    i = j + 1
            toks.append(Token("ID", m.group(0).lower(), variant))
        elif line[i:i + 2] in _TWO:
            toks.append(Token("OP", line[i:i + 2]))
            i += 2
        elif c in _ONE:
            toks.append(Token("OP", c))
            i += 1
        else:
            i += 1
    return toks


def logical_statements(text):
    """Découpe un script en instructions (listes de jetons).

    - une ligne qui finit par « , » ou « \\ » continue sur la suivante ;
    - « : » sépare plusieurs instructions sur une même ligne.
    """
    stmts, acc = [], []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        toks = tokenize_line(line)
        if not toks and acc and acc[-1].type == "OP" and acc[-1].value == ",":
            continue
        cont = bool(toks) and ((toks[-1].type == "OP" and toks[-1].value in (",", "\\"))
                               or (toks[-1].type == "ID" and toks[-1].value in ("parameters", "returned_parameters")))
        if cont and toks[-1].value == "\\":
            toks = toks[:-1]
        acc.extend(toks)
        if cont:
            continue
        cur = []
        for t in acc:
            if t.type == "OP" and t.value == ":":
                if cur:
                    stmts.append(cur)
                cur = []
            else:
                cur.append(t)
        if cur:
            stmts.append(cur)
        acc = []
    # « ELSE instruction » sur une même ligne (IF en bloc) : deux instructions
    out = []
    for st in stmts:
        if len(st) > 1 and st[0].type == "ID" and st[0].value == "else":
            out.append(st[:1])
            out.append(st[1:])
        else:
            out.append(st)
    stmts = out
    if acc:
        stmts.append(acc)
    return stmts
