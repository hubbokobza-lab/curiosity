# -*- coding: utf-8 -*-
"""Doublure d'Eto pour les essais hors Rhino : les vraies fenêtres se construisent, se manipulent et se dessinent en page HTML.
C'est un contrôle du contenu et des dessins, pas de l'aspect exact : la mise en page est celle du navigateur, pas celle de Rhino.
installer() après test_vignettes.entrees() ou à sa place des modules Eto."""
import base64
import html
import sys
import types

LARGEUR_CAR = 0.53       # largeur moyenne d'un caractère, en part du corps


class Evenement(object):
    def __init__(self):
        self.suite = []

    def __iadd__(self, f):
        self.suite.append(f)
        return self

    def __isub__(self, f):
        self.suite.remove(f)
        return self

    def __call__(self, *a):
        for f in list(self.suite):
            f(*a)


EVENEMENTS = ("Paint", "MouseDown", "MouseMove", "MouseWheel", "MouseUp", "MouseLeave", "Click", "GotFocus", "SelectedIndexChanged", "CheckedChanged",
              "ValueChanged", "TextChanged", "KeyDown", "MouseDoubleClick", "Shown", "Scroll", "SizeChanged", "LoadComplete", "UnLoad", "Elapsed", "SelectedValueChanged")
PROPRES = {"Text": "", "Visible": True, "Enabled": True, "Width": -1, "Height": -1, "Content": None, "Font": None, "TextColor": None,
           "BackgroundColor": None, "Padding": None, "Spacing": None, "Checked": False, "Wrap": None}


class Size(object):
    def __init__(self, w, h=None):
        self.Width, self.Height = w, h


class Padding(object):
    def __init__(self, a, b=None, c=None, d=None):
        self.Left, self.Top = a, a if b is None else b
        self.Right, self.Bottom = (a if c is None else c), (self.Top if d is None else d)


class RectangleF(object):
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class Color(object):
    def __init__(self, r, g, b, a=1.0):
        self.R, self.G, self.B, self.A = r, g, b, a

    @staticmethod
    def FromArgb(r, g, b, a=255):
        return Color(r / 255.0, g / 255.0, b / 255.0, a / 255.0)

    def css(self):
        return "rgba(%d,%d,%d,%.2f)" % (round(self.R * 255), round(self.G * 255), round(self.B * 255), self.A)


class Font(object):
    def __init__(self, corps=11, gras=False):
        self.Size, self.gras = corps, gras

    def MeasureString(self, t):
        return Size(len(t) * self.Size * 1.33 * LARGEUR_CAR, self.Size * 1.5)

    def css(self):
        return "font-size:%.1fpx;%s" % (self.Size * 1.25, "font-weight:600;" if self.gras else "")


class Pen(object):
    def __init__(self, c, e=1.0):
        assert isinstance(c, Color)
        self.Color, self.Thickness = c, e


class GraphicsPath(object):
    def __init__(self):
        self.d = ""

    def AddLine(self, *a):
        assert len(a) == 4
        self.d += "%s%.2f %.2fL%.2f %.2f" % (("M", ) + a if not self.d else ("L",) + a)

    def CloseFigure(self):
        self.d += "Z"

    @staticmethod
    def GetRoundRect(r, k):
        g = GraphicsPath()
        g.d = "M%g %gh%ga%g %g 0 0 1 %g %gv%ga%g %g 0 0 1 %g %gh%ga%g %g 0 0 1 %g %gv%ga%g %g 0 0 1 %g %gZ" % (
            r.x + k, r.y, r.w - 2 * k, k, k, k, k, r.h - 2 * k, k, k, -k, k, 2 * k - r.w, k, k, -k, -k, 2 * k - r.h, k, k, k, -k)
        return g


class Bitmap(object):
    """D'un fichier, vide (largeur, hauteur, format) pour y dessiner, ou d'une autre image mise à la taille."""
    def __init__(self, a, b=None, c=None, d=None):
        self.trace = None
        if isinstance(a, Bitmap):
            self.url, self.Width, self.Height = a.url, b, c
        elif isinstance(a, int):
            self.trace, self.Width, self.Height = [], a, b
        else:
            with open(a, "rb") as f:
                brut = f.read()
            self.url = "data:image/jpeg;base64," + base64.b64encode(brut).decode()
            self.Width = self.Height = 512
            import gdl_cadre_images
            self.Width, self.Height = gdl_cadre_images.taille_image(a) or (512, 512)

    def GetPixel(self, x, y):
        assert 0 <= x < self.Width and 0 <= y < self.Height
        return Color.FromArgb(128, 128, 128)

    def svg(self):
        return '<svg width="%d" height="%d" style="vertical-align:middle">%s</svg>' % (self.Width, self.Height, "".join(self.trace or []))


class Graphics(object):
    """Ce qu'un Paint dessine, en SVG. Les types sont ceux qu'Eto accepte : un mauvais appel échoue ici aussi."""
    def __init__(self, b=None):
        self.s = [] if b is None else b.trace

    def Dispose(self):
        pass

    def _n(self, *v):
        assert all(isinstance(x, (int, float)) for x in v), v

    def DrawLine(self, p, a, b, c, d):
        assert isinstance(p, Pen)
        self._n(a, b, c, d)
        self.s.append('<path d="M%.2f %.2fL%.2f %.2f" stroke="%s" stroke-width="%g" stroke-linecap="round"/>' % (a, b, c, d, p.Color.css(), p.Thickness))

    def FillPath(self, c, g):
        assert isinstance(c, Color)
        self.s.append('<path d="%s" fill="%s"/>' % (g.d, c.css()))

    def DrawPath(self, p, g):
        assert isinstance(p, Pen)
        self.s.append('<path d="%s" fill="none" stroke="%s" stroke-width="%g"/>' % (g.d, p.Color.css(), p.Thickness))

    def FillRectangle(self, c, x, y, w, h):
        assert isinstance(c, Color)
        self._n(x, y, w, h)
        self.s.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="%s"/>' % (x, y, max(0, w), max(0, h), c.css()))

    def DrawRectangle(self, p, x, y, w, h):
        self.s.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="none" stroke="%s"/>' % (x, y, w, h, p.Color.css()))

    def FillEllipse(self, c, x, y, w, h):
        self._n(x, y, w, h)
        self.s.append('<ellipse cx="%.2f" cy="%.2f" rx="%.2f" ry="%.2f" fill="%s"/>' % (x + w / 2.0, y + h / 2.0, w / 2.0, h / 2.0, c.css()))

    def DrawText(self, f, c, x, y, t):
        assert isinstance(f, Font) and isinstance(c, Color)
        self._n(x, y)
        self.s.append('<text x="%.2f" y="%.2f" fill="%s" style="%s" textLength="%.1f" lengthAdjust="spacingAndGlyphs">%s</text>' % (
            x, y + f.Size * 1.2, c.css(), f.css(), f.MeasureString(t).Width, html.escape(t)))

    def DrawImage(self, b, x, y, w, h):
        self.s.append('<image href="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (b.url, x, y, w, h))


class Controle(object):
    def __init__(self, *a):
        pass

    def __getattr__(self, n):
        if n in EVENEMENTS:
            e = Evenement()
            object.__setattr__(self, n, e)
            return e
        if n in PROPRES:
            return PROPRES[n]
        raise AttributeError("%s.%s" % (type(self).__name__, n))

    @property
    def Size(self):
        return Size(self.Width, self.Height)

    @Size.setter
    def Size(self, s):
        self.Width, self.Height = s.Width, s.Height
        assert isinstance(s.Width, int) and isinstance(s.Height, int), "taille non entière"

    def Invalidate(self):
        pass

    @property
    def Parent(self):
        return None                # la place vient de Size, pas du parent

    ParentWindow = None

    @property
    def Children(self):
        return list(self.tous())

    def Focus(self):
        self.GotFocus(self, None)

    def enfants(self):
        c = self.Content
        return [c] if isinstance(c, Controle) else []

    def tous(self):
        for c in self.enfants():
            yield c
            for d in c.tous():
                yield d

    # -- page
    def boite(self, plus=""):
        s = plus
        if self.Width > 0:
            s += "width:%dpx;" % self.Width
        if self.Height > 0:
            s += "height:%dpx;" % self.Height
        if self.BackgroundColor is not None:
            s += "background:%s;" % self.BackgroundColor.css()
        p = self.Padding
        if p is not None:
            s += "padding:%dpx %dpx %dpx %dpx;" % (p.Top, p.Right, p.Bottom, p.Left)
        return s

    def page(self):
        if not self.Visible:
            return ""
        return '<div class="%s" style="%s">%s</div>' % (type(self).__name__, self.boite(), self.dedans())

    def dedans(self):
        return "".join(c.page() for c in self.enfants())


class Panel(Controle):
    pass


class Label(Controle):
    def page(self):
        if not self.Visible:
            return ""
        assert isinstance(self.Text, str), self.Text
        c = "color:%s;" % self.TextColor.css() if self.TextColor is not None else ""
        return '<div class="Label" style="%s">%s</div>' % (self.boite(c + (self.Font.css() if self.Font else "")), html.escape(self.Text).replace("\n", "<br>"))


class Drawable(Controle):
    def page(self):
        if not self.Visible:
            return ""
        g = Graphics()
        e = types.SimpleNamespace(Graphics=g)
        self.Paint(self, e)
        return '<svg width="%d" height="%d">%s</svg>' % (self.Width, self.Height, "".join(g.s))


class NumericStepper(Controle):
    """Comme Eto : la valeur lue est bornée et arrondie aux décimales affichées."""
    DecimalPlaces, MinValue, MaxValue, Increment, _v = 0, -1e99, 1e99, 1.0, 0.0

    @property
    def Value(self):
        return round(max(self.MinValue, min(self.MaxValue, self._v)), self.DecimalPlaces)

    @Value.setter
    def Value(self, v):
        avant, self._v = self.Value, float(v)
        if self.Value != avant:
            self.ValueChanged(self, None)

    def page(self):
        t = ("%.*f" % (self.DecimalPlaces, self.Value)).replace(".", ",")
        return '<span class="num%s" style="%s">%s</span>' % ("" if self.Enabled else " gris", self.boite(), t) if self.Visible else ""


class Liste(list):
    Add, Clear = list.append, list.clear


class DropDown(Controle):
    def __init__(self):
        self.Items, self._i = Liste(), -1

    @property
    def SelectedIndex(self):
        return self._i

    @SelectedIndex.setter
    def SelectedIndex(self, i):
        avant, self._i = self._i, i
        if i != avant:
            self.SelectedIndexChanged(self, None)

    def page(self):
        t = self.Items[self._i] if 0 <= self._i < len(self.Items) else ""
        im = getattr(t, "Image", None)
        return '<span class="liste%s" style="%s">%s%s</span>' % ("" if self.Enabled else " gris", self.boite(), im.svg() + " " if im is not None else "",
                                                              html.escape(str(getattr(t, "Text", t)))) if self.Visible else ""


class ImageListItem(object):
    Text, Image, Key = "", None, None


class Slider(Controle):
    MinValue, MaxValue, _v = 0, 100, 0

    @property
    def Value(self):
        return self._v

    @Value.setter
    def Value(self, v):
        assert isinstance(v, int), "un curseur prend un entier"
        avant, self._v = self._v, max(self.MinValue, min(self.MaxValue, v))
        if self._v != avant:
            self.ValueChanged(self, None)

    def page(self):
        k = 100.0 * (self.Value - self.MinValue) / max(1, self.MaxValue - self.MinValue)
        return '<i class="curseur" style="%s"><i style="left:%d%%"></i></i>' % (self.boite(), k) if self.Visible else ""


class FileFilter(object):
    def __init__(self, nom, *ext):
        self.Name, self.Extensions = nom, ext


class OpenFileDialog(object):
    """reponse : fichier « choisi » par l'essai ; None : Annuler."""
    reponse, Title, FileName = None, "", ""

    def __init__(self):
        self.Filters = Liste()

    def ShowDialog(self, parent):
        self.FileName = OpenFileDialog.reponse or ""
        return DialogResult.Ok if OpenFileDialog.reponse else DialogResult.Cancel


class DialogResult(object):
    Ok, Cancel = "Ok", "Cancel"


class CheckBox(Controle):
    @property
    def Checked(self):
        return self.__dict__.get("_c", False)

    @Checked.setter
    def Checked(self, v):
        avant, self._c = self.Checked, v
        if v != avant:
            self.CheckedChanged(self, None)

    def page(self):
        return '<span><i class="case">%s</i> %s</span>' % ("✓" if self.Checked else "", html.escape(self.Text)) if self.Visible else ""


class ColorPicker(Controle):
    Value = None

    def page(self):
        return '<i class="coul" style="background:%s"></i>' % self.Value.css() if self.Visible else ""


class TextBox(Controle):
    """Comme Eto : changer le texte prévient."""
    @property
    def Text(self):
        return self.__dict__.get("_t", "")

    @Text.setter
    def Text(self, t):
        avant, self._t = self.Text, t
        if t != avant:
            self.TextChanged(self, None)

    def page(self):
        return '<span class="num" style="text-align:left;%s">%s</span>' % (self.boite(), html.escape(self.Text)) if self.Visible else ""


class SearchBox(TextBox):
    pass


class TextArea(Controle):
    def page(self):
        return '<div class="zone" style="%s">%s</div>' % (self.boite(), html.escape(self.Text).replace("\n", "<br>")) if self.Visible else ""


class Button(Controle):
    def page(self):
        return '<span class="bouton">%s</span>' % html.escape(self.Text) if self.Visible else ""


class LinkButton(Button):
    pass


class TableCell(object):
    def __init__(self, c=None, large=False):
        self.c, self.large = c, large


class TableRow(object):
    ScaleHeight = False

    def __init__(self, *cases):
        self.cases = list(cases)


class TableLayout(Controle):
    def __init__(self, *a):
        self.Rows = Liste()

    def enfants(self):
        return [q.c for r in self.Rows for q in r.cases if q.c is not None]

    def dedans(self):
        s = self.Spacing or Size(0, 0)
        out = ""
        for r in self.Rows:
            t = "".join('<div style="%s">%s</div>' % ("flex:1;min-width:0" if q.large else "", q.c.page()) for q in r.cases if q.c is not None)
            vide = all(not q.c.Visible for q in r.cases if q.c is not None)
            if not vide:
                out += '<div class="rang" style="gap:%dpx;margin-bottom:%dpx">%s</div>' % (s.Width, s.Height, t)
        return out


class DynamicLayout(TableLayout):
    def AddRow(self, *cs):
        assert all(c is None or isinstance(c, Controle) for c in cs), cs
        self.Rows.Add(TableRow(*[TableCell(c if c is not None else Panel(), c is None or len(cs) == 1) for c in cs]))

    AddSeparateRow = AddRow

    def Add(self, c):
        if c is not None:
            self.AddRow(c)


class StackLayoutItem(object):
    def __init__(self, c, *a):
        self.Control = c


class StackLayout(Controle):
    def __init__(self, *a):
        self.Items = Liste()

    def enfants(self):
        return [getattr(i, "Control", i) for i in self.Items]


class Expander(Controle):
    Expanded, Header = False, None

    def dedans(self):
        return '<div class="av">⌄ %s</div>%s' % (self.Header.Text, self.Content.page() if self.Expanded else "")


class Scrollable(Controle):
    ClientSize, ScrollPosition = Size(600, 600), None

    def dedans(self):
        return self.Content.page()


class ImageView(Controle):
    pass


class UITimer(Controle):
    def Start(self):
        pass

    def Stop(self):
        pass


class Dialog(Controle):
    def __class_getitem__(cls, k):
        return cls

    Title = ""

    def Close(self, r):
        self.resultat = r

    @property
    def ClientSize(self):
        return Size(0, 0)          # pas affichée

    @ClientSize.setter
    def ClientSize(self, s):
        pass


class _Tout(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return n


class Enumeration(metaclass=_Tout):
    pass


CSS = """body{margin:0;padding:16px;font:13px/1.25 -apple-system,sans-serif;background:#9aa3ad;display:flex;flex-wrap:wrap;gap:20px;align-items:flex-start}
.fen{background:#f2f1f0;border-radius:9px;box-shadow:0 8px 24px #0005;overflow:hidden}.fen>b{display:block;padding:6px 12px;background:#e6e5e3;color:#444}
.fen>div{padding:12px;box-sizing:border-box}div{box-sizing:border-box}.rang{display:flex;align-items:center}.TableLayout>.rang,.DynamicLayout>.rang{align-items:center}
.duo>.rang{align-items:flex-start}.Scrollable{overflow:auto;box-sizing:border-box}svg{display:block}
.num,.liste,.bouton{display:inline-block;box-sizing:border-box;background:#fff;border:1px solid #c5c5c5;border-radius:5px;padding:2px 7px;height:23px;white-space:nowrap;overflow:hidden}
.num{text-align:right}.liste:after{content:' ⌄'}.bouton{background:#fff}.gris{opacity:.4}.case{display:inline-block;width:14px;height:14px;border:1px solid #999;border-radius:3px;background:#fff;text-align:center;font:11px/14px sans-serif}
.coul{display:inline-block;width:44px;height:20px;border:1px solid #999;border-radius:4px}.curseur{display:inline-block;position:relative;height:4px!important;background:#bbb;border-radius:2px}.curseur i{position:absolute;top:-5px;width:14px;height:14px;margin-left:-7px;border-radius:7px;background:#fff;border:1px solid #999}
.zone{background:#fff;border:1px solid #ccc;padding:4px;overflow:auto;font-size:12px}
.av{padding:6px 4px;font-weight:600}.vue{background:#fafaf8;display:flex;align-items:center;justify-content:center;color:#999}"""


def page(fenetres):
    """Page HTML de plusieurs fenêtres : [(fenêtre, légende)]."""
    out = ""
    for f, legende in fenetres:
        out += '<div><div style="color:#fff;margin-bottom:4px">%s</div><div class="fen"><b>%s</b><div>%s</div></div></div>' % (
            html.escape(legende), html.escape(f.Title), f.Content.page())
    return "<!DOCTYPE html><meta charset=utf-8><style>%s</style>%s" % (CSS, out)


def installer():
    """Remplace les modules Eto déjà doublés par ceux d'ici."""
    ef, ed = types.ModuleType("Eto.Forms"), types.ModuleType("Eto.Drawing")
    ici = sys.modules[__name__]
    for n in ("Panel", "Label", "Drawable", "NumericStepper", "DropDown", "ImageListItem", "Slider", "FileFilter", "OpenFileDialog", "DialogResult", "CheckBox", "ColorPicker", "TextBox", "SearchBox", "TextArea", "Button", "LinkButton", "TableCell",
              "TableRow", "TableLayout", "DynamicLayout", "StackLayout", "StackLayoutItem", "Expander", "Scrollable", "ImageView", "UITimer", "Dialog"):
        setattr(ef, n, getattr(ici, n))
    ef.Keys = ef.Cursors = ef.WrapMode = ef.VerticalAlignment = ef.HorizontalAlignment = ef.BorderType = ef.Orientation = Enumeration
    for n in ("Size", "Padding", "Color", "Pen", "GraphicsPath", "Bitmap", "Graphics", "RectangleF", "Font"):
        setattr(ed, n, getattr(ici, n))
    ed.SizeF = Size
    ed.FontStyle = types.SimpleNamespace(Bold="gras")
    ed.Fonts = types.SimpleNamespace(Sans=lambda c, s=None: Font(c, s == "gras"))
    ed.SystemFonts = types.SimpleNamespace(Default=lambda c=11: Font(c), Bold=lambda c=11: Font(c, True))
    ed.PixelFormat = ed.ImageInterpolation = Enumeration
    ed.Point = lambda x, y: types.SimpleNamespace(X=x, Y=y)
    ed.SystemColors = types.SimpleNamespace(ControlText=Color.FromArgb(40, 40, 40), ControlBackground=Color.FromArgb(250, 250, 250))
    import importlib
    eto = importlib.import_module("Eto")
    eto.Forms, eto.Drawing = ef, ed
    sys.modules["Eto.Forms"], sys.modules["Eto.Drawing"] = ef, ed
    return ef, ed
