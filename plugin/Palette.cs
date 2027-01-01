using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using Eto.Drawing;
using Eto.Forms;
using Rhino;
using Rhino.Commands;
using Rhino.DocObjects;
using Rhino.Geometry;
using Rhino.Input;
using Rhino.Input.Custom;
using Rhino.PlugIns;
using Rhino.UI;
using Command = Rhino.Commands.Command;

// Palette de Curiosity : panneau ancrable, un bouton par outil. Mode d'emploi, limites et raisons : docs/palette.md
// Boutons, icônes et macros sont des fichiers de rhino/palette/ : en changer ne demande pas de recompiler.
namespace Curiosity
{
    public partial class CuriosityPlugIn
    {
        /// Chargé avec Rhino : sans cela la palette ne peut ni s'ouvrir après l'installation, ni revenir d'une séance à
        /// l'autre. Aucun code Python n'est lancé à ce moment. Palette refusée au démarrage : plus de raison de charger
        /// le plugin avant sa première commande.
        public override PlugInLoadTime LoadTime => Palette.AuDemarrage ? PlugInLoadTime.AtStartup : PlugInLoadTime.WhenNeededIgnoreDockingBars;
    }

    static class Palette
    {
        const string Cle = "Curiosity.palette";         // la même dans rhino/gdl_palette.py
        const string Temoin = "palette-ouverte.txt";
        public static readonly Guid Id = typeof(PalettePanneau).GUID;

        public static void Brancher(PlugIn plugin)
        {
            try
            {
                Panels.RegisterPanel(plugin, typeof(PalettePanneau), "Curiosity", Icone(), PanelType.PerDoc);
                if (!RhinoApp.IsRunningHeadless && (!AuDemarrage || !File.Exists(CheminTemoin))) RhinoApp.Idle += PremiereFois;
            }
            catch (Exception ex) { Dire(ex); }          // une palette absente ne doit pas empêcher les commandes
        }

        static System.Drawing.Icon Icone()
        {
            try
            {
                using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("Curiosity.palette.ico"))
                    return new System.Drawing.Icon(s);
            }
            catch (Exception) { return null; }
        }

        public static void Dire(Exception ex)
        {
            RhinoApp.WriteLine("Curiosity, palette : {0}", ex.Message);
        }

        // -- première ouverture -------------------------------------------------------------------------------------
        /// Le témoin est dans le dossier du paquet, au-dessus de celui de la version : une mise à jour ne rouvre pas la
        /// palette, une désinstallation l'emporte avec le reste.
        static string CheminTemoin
        {
            get
            {
                var version = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
                var paquet = Path.GetDirectoryName(version) ?? "";
                return Path.Combine(File.Exists(Path.Combine(paquet, "manifest.txt")) ? paquet : version, Temoin);
            }
        }

        static void PremiereFois(object sender, EventArgs e)
        {
            if (RhinoDoc.ActiveDoc == null) return;     // Mac : pas encore de document
            RhinoApp.Idle -= PremiereFois;
            try
            {
                if (!AuDemarrage)                       // Rhino l'a peut-être rouverte comme à la séance d'avant
                {
                    if (!_demandee && Panels.IsPanelVisible(Id)) Panels.ClosePanel(Id);
                    return;
                }
                File.WriteAllText(CheminTemoin, "La palette de Curiosity s'est ouverte une fois. Effacer ce fichier la rouvre au prochain lancement.");
                Ouvrir();
            }
            catch (Exception ex) { Dire(ex); }
        }

        static bool _demandee;      // ouverte par l'utilisateur pendant cette séance

        public static void Ouvrir()
        {
            _demandee = true;
            if (!Panels.OpenPanelAsSibling(Id, PanelIds.Layers)) Panels.OpenPanel(Id);   // Windows : à côté des calques
        }

        /// Réglage « Ouvrir la palette avec Rhino » : un fichier présent dans le dossier de données = non.
        public static bool AuDemarrage
        {
            get => !Refuse("palette-pas-au-demarrage.txt");
            set => Refuser("palette-pas-au-demarrage.txt", !value, "La palette de Curiosity ne s'ouvre pas avec Rhino. Effacer ce fichier la rouvre.");
        }

        /// Réglage « Démonstrations au survol », de la même façon.
        public static bool Demonstrations
        {
            get => !Refuse("palette-sans-demonstrations.txt");
            set => Refuser("palette-sans-demonstrations.txt", !value, "La palette de Curiosity ne montre pas de démonstration au survol. Effacer ce fichier les remet.");
        }

        static bool Refuse(string nom)
        {
            try { return File.Exists(Path.Combine(Path.GetDirectoryName(MesMacros), nom)); }
            catch (Exception) { return false; }
        }

        static void Refuser(string nom, bool refus, string texte)
        {
            var f = Path.Combine(Path.GetDirectoryName(MesMacros), nom);
            if (!refus) { File.Delete(f); return; }
            Directory.CreateDirectory(Path.GetDirectoryName(f));
            File.WriteAllText(f, texte);
        }

        // -- durées, en millisecondes : _-CuriosityPalette _Mesures ---------------------------------------------------
        public static double Chargement, Fabrication, Icones;

        public static void Mesures()
        {
            RhinoApp.WriteLine("Curiosity : chargement du plugin {0:0.0} ms ; panneau {1:0.0} ms ; lecture des icônes {2:0.0} ms (0 : pas encore affiché).",
                Chargement, Fabrication, Icones);
        }

        // -- lancer un outil ----------------------------------------------------------------------------------------
        /// Dépose une demande que le script Python lira (gdl_palette.demande) ; rien n'est écrit dans le document.
        public static void Demander(string demande)
        {
            AppDomain.CurrentDomain.SetData(Cle, demande == null ? null : DateTime.UtcNow.Ticks + "|" + demande);
        }

        public static Result Outil(string cle)
        {
            Demander("outil:" + cle);
            try { return CuriosityPlugIn.RunPython("gdl.py", true); }
            finally { Demander(null); }
        }

        /// Depuis la palette : comme un bouton de barre d'outils, « ! » abandonne la commande en cours. La sélection reste.
        public static void Commande(string commande, string demande = null)
        {
            Application.Instance.AsyncInvoke(() =>
            {
                try
                {
                    RhinoApp.SetFocusToMainWindow();
                    Demander(demande);
                    RhinoApp.RunScript("! _" + commande, false);
                }
                catch (Exception ex) { Dire(ex); }
            });
        }

        // -- fichiers -----------------------------------------------------------------------------------------------
        /// Toujours un fichier du poste, à côté du .rhp (ou dans le dépôt pour un plugin construit sur place). Pas ScriptPath :
        /// avec CuriosityDev, il compare tout le code avec le serveur, et le panneau peut s'afficher au démarrage de Rhino.
        public static string Fichier(string nom)
        {
            var paquet = Path.Combine(CuriosityPlugIn.PythonDir, "rhino", "palette", nom);
            if (File.Exists(paquet)) return paquet;
            var ici = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            var depot = Path.GetFullPath(Path.Combine(ici, "..", "..", "rhino", "palette", nom));
            return File.Exists(depot) ? depot : paquet;
        }

        /// macros.txt de l'utilisateur, dans le dossier de données de Curiosity (même règle que gdl_sync.dossier).
        public static string MesMacros
        {
            get
            {
                foreach (var v in new[] { "CURIOSITY_DATA", "RHINOTHEQUE_DATA", "GDL_RHINO_DATA" })
                {
                    var d = System.Environment.GetEnvironmentVariable(v);
                    if (!string.IsNullOrEmpty(d)) return Path.Combine(d, "macros.txt");
                }
                var b = Rhino.Runtime.HostUtils.RunningOnOSX
                    ? Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.UserProfile), "Library", "Application Support")
                    : System.Environment.GetFolderPath(System.Environment.SpecialFolder.ApplicationData);
                return Path.Combine(b, "Curiosity", "macros.txt");
            }
        }

        public static void OuvrirMesMacros()
        {
            var f = MesMacros;
            if (!File.Exists(f))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(f));
                File.WriteAllText(f, "# Mes macros Curiosity, une par ligne. Elles apparaissent au clic droit sur le bouton de l'outil.\n"
                    + "# clé du bouton | nom | outil:variante | {\"réglage\": valeur}      longueurs en mètres\n"
                    + "# garde-corps | Garde-corps de balcon | garde-corps:Barreaux | {\"hauteur_mode\": \"main\", \"hauteur\": 1.1}\n");
            }
            Application.Instance.Open(f);
        }
    }

    // ----------------------------------------------------------------------------------------------------------------
    // Panneau
    // ----------------------------------------------------------------------------------------------------------------
    [Guid("6C0B7C5E-2B0E-4B61-9C0C-0C2F0A7D51B4")]
    public class PalettePanneau : Panel
    {
        const int Case = 36, Marge = 4, Trait = 9, Ascenseur = 18;
        readonly PixelLayout _plan = new PixelLayout();
        readonly Scrollable _vue;
        readonly List<Control> _elements = new List<Control>();
        Size _place;

        /// Rhino fabrique le panneau : constructeur public sans argument.
        public PalettePanneau()
        {
            var montre = System.Diagnostics.Stopwatch.StartNew();
            _vue = new Scrollable { Border = BorderType.None, ExpandContentWidth = false, ExpandContentHeight = false, Content = _plan };
            Content = _vue;
            MinimumSize = new Size(Case + 2 * Marge, Case + 2 * Marge);
            try
            {
                foreach (var b in DonneesPalette.Boutons(Palette.Fichier("boutons.txt")))
                {
                    var c = b.Cle.Length == 0 ? (Control)new TraitPalette() : new CasePalette(b) { Size = new Size(Case, Case) };
                    _elements.Add(c);
                    _plan.Add(c, 0, 0);
                }
            }
            catch (Exception ex)
            {
                Palette.Dire(ex);
                Content = new Label { Text = "Palette illisible : réinstaller le paquet Curiosity.", Wrap = WrapMode.Word };
                return;
            }
            _vue.SizeChanged += (s, e) => Placer();
            Placer();
            Palette.Fabrication = montre.Elapsed.TotalMilliseconds;
        }

        /// Range les boutons en lignes selon la largeur du panneau : une colonne ancrée sur un bord, une bande en haut.
        void Placer()
        {
            try
            {
                var l = Math.Max(_vue.Width > 0 ? _vue.Width : 200, Case + 2 * Marge);
                var h = Math.Max(_vue.Height, 0);
                if (_place == new Size(l, h)) return;
                _place = new Size(l, h);
                var bande = h > 0 && h < 2 * (Case + Marge) + Trait;      // ancrée en haut ou en bas : une seule rangée visible
                var bas = Ranger(l, bande);
                if (h > 0 && bas > h) bas = Ranger(l = Math.Max(l - Ascenseur, Case + 2 * Marge), bande);   // place de l'ascenseur
                // au moins la hauteur visible : sur Mac, un contenu plus court se range en bas
                _plan.Size = new Size(l, Math.Max(bas, h));
            }
            catch (Exception ex) { Palette.Dire(ex); }
        }

        /// Place les éléments dans cette largeur ; rend la hauteur occupée. bande : le trait est debout et les groupes se suivent,
        /// sinon le second (catalogue, mise à jour, aide) passe sous la rangée visible.
        int Ranger(int l, bool bande)
        {
            int x = Marge, y = Marge;
            foreach (var c in _elements)
            {
                if (c is TraitPalette && bande)
                {
                    c.Size = new Size(Trait, Case);
                    _plan.Move(c, x, y);
                    x += Trait + 2;
                    continue;
                }
                if (c is TraitPalette)
                {
                    if (x > Marge) y += Case + 2;
                    c.Size = new Size(l - 2 * Marge, Trait);
                    _plan.Move(c, Marge, y);
                    x = Marge;
                    y += Trait;
                    continue;
                }
                if (x > Marge && x + Case + Marge > l) { x = Marge; y += Case + 2; }
                _plan.Move(c, x, y);
                x += Case + 2;
            }
            return y + Case + Marge;
        }
    }

    static class EncrePalette
    {
        /// Couleur du texte des panneaux. Windows : celle du thème de Rhino, que le système ignore ; Mac : celle du système.
        public static Color Texte
        {
            get
            {
                if (Rhino.Runtime.HostUtils.RunningOnOSX) return SystemColors.ControlText;
                var c = Rhino.ApplicationSettings.AppearanceSettings.GetPaintColor(Rhino.ApplicationSettings.PaintColor.TextEnabled);
                return Color.FromArgb(c.R, c.G, c.B);
            }
        }

        public static Color Fondue(float a)
        {
            var c = Texte;
            return new Color(c.R, c.G, c.B, a);
        }
    }

    class TraitPalette : Drawable
    {
        protected override void OnPaint(PaintEventArgs e)
        {
            try
            {
                var p = new Pen(EncrePalette.Fondue(0.2f), 1);
                if (Height > Width) e.Graphics.DrawLine(p, Width / 2f, 4, Width / 2f, Height - 4);
                else e.Graphics.DrawLine(p, 2, Height / 2f, Width - 2, Height / 2f);
            }
            catch (Exception) { }
        }
    }

    /// Un bouton : clic, l'outil ; clic droit (ou Ctrl+clic sur Mac), catalogue et macros de l'outil.
    class CasePalette : Drawable
    {
        const float Dessin = 24f, Grille = 20f;
        readonly BoutonPalette _b;
        List<TracePalette> _icone;          // lue au premier dessin : un panneau caché ne lit aucune icône
        bool _survol, _appui;
        ContextMenu _menu;          // gardé : un menu sans référence peut disparaître avant le clic

        public CasePalette(BoutonPalette b)
        {
            _b = b;
            Infobulle();
        }

        /// Démonstrations refusées : l'infobulle du système, avec le même texte que la carte. Rend le réglage.
        bool Infobulle()
        {
            var demo = Palette.Demonstrations;
            var t = demo ? null : _b.Nom + (_b.Pose.Length > 0 ? " (" + _b.Pose + ")" : "") + (_b.Categorie.Length > 0 ? "\nClic droit : catalogue et macros" : "");
            if (ToolTip != t) ToolTip = t;
            return demo;
        }

        static List<TracePalette> Lire(string cle)
        {
            var montre = System.Diagnostics.Stopwatch.StartNew();
            try
            {
                var f = Palette.Fichier(Path.Combine("icones", cle + ".svg"));
                return File.Exists(f) ? DonneesPalette.Icone(File.ReadAllText(f)) : new List<TracePalette>();
            }
            catch (Exception) { return new List<TracePalette>(); }      // le bouton montre alors le début de son nom
            finally { Palette.Icones += montre.Elapsed.TotalMilliseconds; }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            try
            {
                if (_icone == null) _icone = Lire(_b.Cle);
                var g = e.Graphics;
                g.AntiAlias = true;
                if (_survol || _appui)
                    g.FillPath(EncrePalette.Fondue(_appui ? 0.2f : 0.09f), GraphicsPath.GetRoundRect(new RectangleF(1, 1, Width - 2, Height - 2), 5));
                if (_icone.Count == 0) { g.DrawText(SystemFonts.Default(), EncrePalette.Texte, 4, 8, _b.Nom.Substring(0, Math.Min(3, _b.Nom.Length))); return; }
                Dessiner(g, _icone, (Width - Dessin) / 2f, (Height - Dessin) / 2f);
            }
            catch (Exception) { }       // une exception dans un dessin fermerait Rhino sur Mac
        }

        public static void Dessiner(Graphics g, List<TracePalette> icone, float x0, float y0)
        {
            float k = Dessin / Grille;
            Func<float, float> X = v => x0 + v * k, Y = v => y0 + v * k;
            foreach (var t in icone)
            {
                var p = new GraphicsPath();
                float x = 0, y = 0;
                foreach (var o in t.Operations)
                {
                    var v = o.Value;
                    if (o.Key == 'Z') { p.CloseFigure(); continue; }
                    float x1 = X(v[v.Length - 2]), y1 = Y(v[v.Length - 1]);
                    if (o.Key == 'M') { p.StartFigure(); p.MoveTo(x1, y1); }
                    else if (o.Key == 'L') p.LineTo(x1, y1);
                    else p.AddBezier(new PointF(x, y), new PointF(X(v[0]), Y(v[1])), new PointF(X(v[2]), Y(v[3])), new PointF(x1, y1));
                    x = x1; y = y1;
                }
                g.DrawPath(new Pen(t.Appui ? EncrePalette.Fondue(0.45f) : EncrePalette.Texte, 1.4f * k) { LineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round }, p);
            }
        }

        protected override void OnMouseEnter(MouseEventArgs e)
        {
            _survol = true;
            Invalidate();
            try { if (Infobulle()) CarteDemo.Attendre(this, _b); }
            catch (Exception ex) { Palette.Dire(ex); }
        }

        protected override void OnMouseLeave(MouseEventArgs e)
        {
            _survol = _appui = false;
            Invalidate();
            try { CarteDemo.Fermer(); }
            catch (Exception ex) { Palette.Dire(ex); }
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            try
            {
                e.Handled = true;
                CarteDemo.Fermer();
                if (e.Buttons == MouseButtons.Alternate || (e.Buttons == MouseButtons.Primary && e.Modifiers == Keys.Control)) Menu();
                else if (e.Buttons == MouseButtons.Primary) { _appui = true; Invalidate(); }
            }
            catch (Exception ex) { Palette.Dire(ex); }
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            try
            {
                if (!_appui) return;
                e.Handled = true;
                _appui = false;
                Invalidate();
                if (e.Location.X >= 0 && e.Location.Y >= 0 && e.Location.X <= Width && e.Location.Y <= Height)
                {
                    if (_b.Cle == "aide") MenuAide();
                    else Palette.Commande(_b.Commande);
                }
            }
            catch (Exception ex) { Palette.Dire(ex); }
        }

        /// « Aide » : ses liens en menu, sans passer par la ligne de commande.
        void MenuAide()
        {
            _menu = new ContextMenu();
            foreach (var l in DonneesPalette.Aide(Palette.Fichier("aide.txt")))
            {
                var adresse = l[2];
                Ligne(l[0], () => Application.Instance.Open(adresse));
            }
            _menu.Show(this);
        }

        void Menu()
        {
            _menu = new ContextMenu();
            if (_b.Categorie.Length > 0)
            {
                Ligne("Catalogue : " + _b.Categorie + "…", () => Palette.Commande("Curiosity", "catalogue:" + _b.Categorie));
                var macros = DonneesPalette.Macros(Palette.Fichier("macros.txt"), Palette.MesMacros).Where(m => m.Bouton == _b.Cle).ToList();
                if (macros.Count > 0) _menu.Items.Add(new SeparatorMenuItem());
                foreach (var m in macros)
                {
                    var nom = m.Nom;
                    Ligne(nom, () => Palette.Commande("CuriosityMacro \"" + nom.Replace("\"", "") + "\""));
                }
                _menu.Items.Add(new SeparatorMenuItem());
            }
            Ligne("Enregistrer l'objet sélectionné comme macro…", () => Palette.Commande("CuriosityMacroEnregistrer"));
            Ligne("Fichier de mes macros…", Palette.OuvrirMesMacros);
            var demarrage = new CheckMenuItem { Text = "Ouvrir la palette avec Rhino", Checked = Palette.AuDemarrage };
            demarrage.Click += (s, e) => { try { Palette.AuDemarrage = !Palette.AuDemarrage; } catch (Exception ex) { Palette.Dire(ex); } };
            _menu.Items.Add(demarrage);
            var demos = new CheckMenuItem { Text = "Démonstrations au survol", Checked = Palette.Demonstrations };
            demos.Click += (s, e) => { try { Palette.Demonstrations = !Palette.Demonstrations; Infobulle(); } catch (Exception ex) { Palette.Dire(ex); } };
            _menu.Items.Add(demos);
            Ligne("Masquer la palette", () => Palette.Commande("CuriosityPalette"));
            _menu.Show(this);
        }

        void Ligne(string texte, Action f)
        {
            var i = new ButtonMenuItem { Text = texte.Replace("&", "&&") };
            i.Click += (s, e) => { try { f(); } catch (Exception ex) { Palette.Dire(ex); } };
            _menu.Items.Add(i);
        }
    }

    // ----------------------------------------------------------------------------------------------------------------
    // Commandes. CuriosityMurRideau, CuriosityFenetre, CuriosityIFC… sont dans Curiosity.cs.
    // ----------------------------------------------------------------------------------------------------------------
    /// CuriosityPalette : montre la palette, ou la cache si elle est au premier plan.
    /// _-CuriosityPalette : réglage AuDemarrage=Oui/Non, et Mesures (durées de chargement et d'affichage).
    public class PaletteCommand : Command
    {
        public override string EnglishName => "CuriosityPalette";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            if (mode == RunMode.Scripted)
            {
                var go = new GetOption();
                go.SetCommandPrompt("Palette de Curiosity");
                go.AcceptNothing(true);
                var ouvrir = new OptionToggle(Palette.AuDemarrage, "Non", "Oui");
                go.AddOptionToggle("AuDemarrage", ref ouvrir);
                var mesures = go.AddOption("Mesures");
                while (go.Get() == GetResult.Option)
                    if (go.OptionIndex() == mesures) Palette.Mesures();
                    else Palette.AuDemarrage = ouvrir.CurrentValue;
                return Result.Success;
            }
            if (Panels.IsPanelVisible(Palette.Id, true)) Panels.ClosePanel(Palette.Id);
            else Palette.Ouvrir();
            return Result.Success;
        }
    }

    /// CuriosityAide : le guide (Entrée), les vidéos ou les questions, dans le navigateur.
    public class AideCommand : Command
    {
        public override string EnglishName => "CuriosityAide";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            var liens = DonneesPalette.Aide(Palette.Fichier("aide.txt"));
            if (liens.Count == 0) return Result.Failure;
            var go = new GetOption();
            go.SetCommandPrompt("Aide de Curiosity, Entrée pour le guide");
            go.AcceptNothing(true);
            foreach (var l in liens) go.AddOption(l[1]);
            var r = go.Get();
            if (r == GetResult.Cancel) return Result.Cancel;
            Application.Instance.Open(liens[r == GetResult.Option ? go.OptionIndex() - 1 : 0][2]);
            return Result.Success;
        }
    }

    /// Un outil, sans passer par le catalogue : clé d'un bouton, voir rhino/gdl_palette.py.
    public abstract class OutilCommand : Command
    {
        protected abstract string Cle { get; }
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => Palette.Outil(Cle);
    }

    [CommandStyle(Style.ScriptRunner)]
    public class GardeCorpsCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityGardeCorps";
        protected override string Cle => "garde-corps";
    }

    /// Selon la sélection : rectangle, trémie ; courbe ouverte, ligne de foulée ; rien, un point.
    [CommandStyle(Style.ScriptRunner)]
    public class PoserEscalierCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityPoserEscalier";
        protected override string Cle => "escalier";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class MoulureCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityMoulure";
        protected override string Cle => "moulure";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class CuisineCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityCuisine";
        protected override string Cle => "cuisine";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class BanquetteCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityBanquette";
        protected override string Cle => "banquette";
    }

    /// Rideau de tissu, sur une surface verticale (rien à voir avec CuriosityMurRideau).
    [CommandStyle(Style.ScriptRunner)]
    public class RideauCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityRideau";
        protected override string Cle => "rideau";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class CoussinsCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityCoussins";
        protected override string Cle => "coussins";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class CadresCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityCadres";
        protected override string Cle => "cadres";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class TapisCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityTapis";
        protected override string Cle => "tapis";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class MobilierCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityMobilier";
        protected override string Cle => "mobilier";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class PiedsCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityPieds";
        protected override string Cle => "pieds";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class CeramiquesCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityCeramiques";
        protected override string Cle => "ceramiques";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class ProfilCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityProfil";
        protected override string Cle => "tour";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class LuminairesCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityLuminaires";
        protected override string Cle => "luminaires";
    }

    /// Sans bouton depuis la 0.5.3 : chaque disposition est avec ce qu'elle pose. Gardée pour les alias et les habitudes.
    [CommandStyle(Style.ScriptRunner)]
    public class DispositionsCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityDispositions";
        protected override string Cle => "dispositions";
    }

    [CommandStyle(Style.ScriptRunner)]
    public class VegetationCommand : OutilCommand
    {
        public override string EnglishName => "CuriosityVegetation";
        protected override string Cle => "vegetation";
    }

    /// CuriosityModifier : rouvre les options de l'objet Curiosity sélectionné, ou de celui qu'on désigne.
    [CommandStyle(Style.ScriptRunner)]
    public class ModifierCommand : Command
    {
        public override string EnglishName => "CuriosityModifier";

        static bool EstCuriosity(RhinoObject o) =>
            o != null && (!string.IsNullOrEmpty(o.Attributes.GetUserString("GDL_ID")) || !string.IsNullOrEmpty(o.Attributes.GetUserString("Curiosity Mur-rideau")));

        class Designer : GetObject
        {
            public override bool CustomGeometryFilter(RhinoObject o, GeometryBase g, ComponentIndex i) => EstCuriosity(o);
        }

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            if (!doc.Objects.GetSelectedObjects(false, false).Any(EstCuriosity))
            {
                var go = new Designer();
                go.SetCommandPrompt("Objet Curiosity à modifier");
                go.SubObjectSelect = false;
                go.EnablePreSelect(false, true);
                if (go.Get() != GetResult.Object) return Result.Cancel;
                var id = go.Object(0).ObjectId;
                doc.Objects.UnselectAll();
                doc.Objects.Select(id);
            }
            Palette.Demander(null);
            return CuriosityPlugIn.RunPython("gdl.py", true);
        }
    }

    /// CuriosityMacro : pose un outil avec des réglages enregistrés. Dans un alias ou un bouton : _CuriosityMacro Plinthe_droite
    [CommandStyle(Style.ScriptRunner)]
    public class MacroCommand : Command
    {
        public override string EnglishName => "CuriosityMacro";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            var gs = new GetString();
            gs.SetCommandPrompt("Nom de la macro (espaces remplacés par _, ou nom entre guillemets)");
            if (gs.Get() != GetResult.String) return Result.Cancel;
            Palette.Demander("macro:" + gs.StringResult().Trim().Trim('"'));
            try { return CuriosityPlugIn.RunPython("palette_macro.py", true); }
            finally { Palette.Demander(null); }
        }
    }

    /// CuriosityMacroEnregistrer : l'outil et les réglages de l'objet sélectionné deviennent une macro.
    [CommandStyle(Style.ScriptRunner)]
    public class MacroEnregistrerCommand : Command
    {
        public override string EnglishName => "CuriosityMacroEnregistrer";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            Palette.Demander("retenir:");
            try { return CuriosityPlugIn.RunPython("palette_macro.py"); }
            finally { Palette.Demander(null); }
        }
    }
}
