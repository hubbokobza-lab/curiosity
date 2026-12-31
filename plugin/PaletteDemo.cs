using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Eto.Drawing;
using Eto.Forms;

// Démonstrations de la palette : une petite carte animée quand la souris s'arrête sur un bouton. Voir docs/palette.md
// Les images et les courbes viennent de rhino/palette/demos/, fabriqué par tools/demos_palette.py avec le code des outils.
namespace Curiosity
{
    /// Une démonstration : pour chaque étape, la courbe et ses points (dans l'image, en points d'écran) et une case de la planche.
    class DonneesDemo
    {
        public const int Largeur = 320, Hauteur = 200, Net = 2;     // les mêmes que dans tools/demos_palette.py ; Net : pixels par point
        public RectangleF Place;                                    // où l'image de l'objet se pose
        public int Colonnes = 1, Tire;                              // Tire : rang du point que le curseur déplace
        public readonly List<PointF[]> Courbes = new List<PointF[]>(), Points = new List<PointF[]>();
        public readonly List<string> Types = new List<string>();    // autres types sur la dernière courbe : une case chacun, à la suite
        public string Titre = "Changer de type";                    // ce qu'on lit devant leur nom
        public PointF[][] Isos;                                     // surface libre : ses lignes intérieures, avant que l'objet les cache
        public int Rangee;                                          // surface libre : nombre de points de contrôle par rangée de leur grille, 0 sinon
        public int Tire2 = -1, Geste;                               // second geste : son point (-1 : aucun) et l'étape où il commence
        public int[] Cases;                                         // case de chaque étape puis de chaque type ; null : une chacun, dans l'ordre
        public int Decor = -1;                                      // case de ce qui est là avant l'objet (le mur d'une fenêtre), ou -1
        public bool Plein, Dessus, Seul;                            // surface tracée teintée ; courbe dessinée par-dessus l'objet ; effacée quand le type change

        public static DonneesDemo Lire(string fichier)
        {
            var d = new DonneesDemo();
            foreach (var l in File.ReadAllLines(fichier, Encoding.UTF8))
            {
                if (l.Length == 0 || l[0] == '#') continue;
                var t = l.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                if (t[0] == "type") { d.Types.Add(l.Substring(5).Trim()); continue; }
                if (t[0] == "titre") { d.Titre = l.Substring(6).Trim(); continue; }
                var v = t.Skip(1).Select(x => float.Parse(x, NumberStyles.Float, CultureInfo.InvariantCulture)).ToArray();
                if (t[0] == "image") { d.Place = new RectangleF(v[0], v[1], v[2], v[3]); d.Colonnes = (int)v[4]; }
                else if (t[0] == "tire") d.Tire = (int)v[0];
                else if (t[0] == "grille") d.Rangee = (int)v[1];
                else if (t[0] == "puis") { d.Tire2 = (int)v[0]; d.Geste = (int)v[1]; }
                else if (t[0] == "isos")
                    d.Isos = Enumerable.Range(0, (v.Length - 1) / 2).Select(i => new PointF(v[2 * i + 1], v[2 * i + 2])).Select((p, i) => new { p, i })
                        .GroupBy(q => q.i / (int)v[0], q => q.p).Select(q => q.ToArray()).ToArray();
                else if (t[0] == "cases") d.Cases = v.Select(x => (int)x).ToArray();
                else if (t[0] == "decor") d.Decor = (int)v[0];
                else if (t[0] == "plein") d.Plein = v[0] > 0;
                else if (t[0] == "dessus") d.Dessus = v[0] > 0;
                else if (t[0] == "seul") d.Seul = v[0] > 0;
                else (t[0] == "courbe" ? d.Courbes : d.Points).Add(Enumerable.Range(0, v.Length / 2).Select(i => new PointF(v[2 * i], v[2 * i + 1])).ToArray());
            }
            if (d.Courbes.Count == 0 || d.Courbes.Count != d.Points.Count || (d.Cases != null && d.Cases.Length != d.Courbes.Count + d.Types.Count)
                || (d.Rangee > 0 && d.Isos == null)) throw new FormatException("démonstration illisible");
            return d;
        }
    }

    /// Le dessin d'une démonstration à un instant donné : tracer, poser, tirer un point, refaire, changer de type.
    class DessinDemo : IDisposable
    {
        // instants, en secondes
        const float Trace0 = 0.2f, Trace1 = 1.15f, Pose0 = 1.25f, Pose1 = 1.6f, Va0 = 1.65f, Va1 = 2.05f, Tire0 = 2.2f, Tire1 = 3.1f,
            Type0 = 3.7f, UnType = 0.55f, Efface = 0.2f;
        static readonly Color Bleu = Color.FromArgb(38, 120, 240);

        readonly DonneesDemo _d;
        readonly Bitmap _planche;
        readonly Color _encre;

        /// Une boucle : les types défilent, le dernier reste un peu plus longtemps.
        const float Second = 1.3f;                                  // durée du second geste, quand il y en a un
        float Types0 => Type0 + (_d.Tire2 >= 0 ? Second : 0);
        float Part0 => Types0 + _d.Types.Count * UnType + 0.35f;
        public float Duree => Part0 + Efface + 0.15f;

        /// texte : le fichier « .txt », les planches à côté. Lève une exception si l'une manque.
        public DessinDemo(string texte, bool sombre)
        {
            _d = DonneesDemo.Lire(texte);
            _encre = Encre(sombre);
            _planche = new Bitmap(texte.Substring(0, texte.Length - 4) + (sombre ? "-sombre.png" : "-clair.png"));
        }

        public static Color Encre(bool sombre) => sombre ? Color.FromArgb(236, 236, 238) : Color.FromArgb(28, 28, 30);

        public void Dispose() { _planche.Dispose(); }

        static float Doux(float t, float a, float b)
        {
            t = Math.Max(0, Math.Min(1, (t - a) / (b - a)));
            return t * t * (3 - 2 * t);
        }

        static PointF Entre(PointF a, PointF b, float t) => new PointF(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t);

        static float Ecart(PointF a, PointF b) => (float)Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Y - b.Y) * (a.Y - b.Y));

        /// Le début de la ligne, jusqu'à cette part de sa longueur.
        static List<PointF> Debut(PointF[] p, float part)
        {
            float reste = part * Enumerable.Range(1, p.Length - 1).Sum(i => Ecart(p[i - 1], p[i]));
            var r = new List<PointF> { p[0] };
            for (int i = 1; i < p.Length && reste > 0; i++)
            {
                var l = Ecart(p[i - 1], p[i]);
                r.Add(l <= reste ? p[i] : Entre(p[i - 1], p[i], reste / l));
                reste -= l;
            }
            return r;
        }

        /// t : secondes depuis l'ouverture ; fond : couleur de la carte, pour l'effacement de la fin.
        public void Dessiner(Graphics g, float x0, float y0, float t, Color fond)
        {
            t %= Duree;
            var n = _d.Courbes.Count;
            var deux = _d.Tire2 >= 0;
            var etape = !deux ? (int)Math.Round(Doux(t, Tire0, Tire1) * (n - 1)) : (int)Math.Round(Doux(t, Tire0, Tire1) * _d.Geste
                + Doux(t, Tire0 + Second, Tire1 + Second) * (n - 1 - _d.Geste));
            var type = Math.Min(_d.Types.Count, (int)Math.Floor((t - Types0) / UnType) + 1);      // 0 ou moins : celui du départ
            var image = type > 0 ? n - 1 + type : etape;
            if (_d.Cases != null) image = _d.Cases[image];
            var courbe = _d.Courbes[etape];
            var points = _d.Points[etape];
            var trace = Doux(t, Trace0, Trace1);
            var ligne = trace < 1 ? Debut(courbe, trace) : courbe.ToList();
            Func<PointF, PointF> ici = p => new PointF(x0 + p.X, y0 + p.Y);

            var pose = Doux(t, Pose0, Pose1);
            if (_d.Decor >= 0 && pose < 1) Case(g, x0, y0, _d.Decor, pose, 1);
            if (!_d.Dessus) Ligne(g, ligne.Select(ici).ToArray(), trace);
            if (pose > 0) Case(g, x0, y0, image, 0, pose);      // l'objet apparaît du départ vers l'arrivée de la courbe
            var efface = _d.Seul && type > 0;                       // un profil n'est pas celui du modèle suivant
            if (_d.Dessus && !efface) Ligne(g, ligne.Select(ici).ToArray(), trace);
            if (_d.Rangee > 0) Grille(g, x0, y0, etape, trace, pose);
            var bout = ligne[ligne.Count - 1];
            var tire = deux && t >= Tire1 + 0.1f ? _d.Tire2 : _d.Tire;
            var depart = tire == _d.Tire ? 0 : Second;
            var tenu = t >= Tire0 + depart - 0.1f && t < Tire1 + depart + 0.1f;
            for (int i = 0; i < points.Length && !efface; i++)
                if (trace >= 1 || (_d.Rangee == 0 && t > Trace0 && Passe(courbe, points[i], ligne)))
                    Point(g, ici(points[i]), i == tire && tenu);
            var curseur = t < Va0 ? bout : t < Va1 ? Entre(bout, points[_d.Tire], Doux(t, Va0, Va1)) : points[_d.Tire];
            if (depart > 0) curseur = Entre(curseur, points[tire], Doux(t, Tire1 + 0.1f, Tire0 + Second - 0.1f));
            Curseur(g, ici(curseur));
            if (type > 0) g.DrawText(SystemFonts.Default(), _encre, x0, y0, _d.Titre + " : " + _d.Types[type - 1]);
            var part = Doux(t, Part0, Part0 + Efface);
            if (part > 0) g.FillRectangle(new Color(fond, part), x0, y0, DonneesDemo.Largeur, DonneesDemo.Hauteur);
        }

        /// Une case de la planche à sa place, entre deux parts de sa largeur.
        void Case(Graphics g, float x0, float y0, int n, float de, float a)
        {
            float net = DonneesDemo.Net, x = _d.Place.Width * de, l = _d.Place.Width * a - x, h = _d.Place.Height;
            g.DrawImage(_planche, new RectangleF((n % _d.Colonnes * _d.Place.Width + x) * net, n / _d.Colonnes * h * net, l * net, h * net),
                new RectangleF(x0 + _d.Place.X + x, y0 + _d.Place.Y, l, h));
        }

        /// Une surface libre : ses lignes, cachées par l'objet dès qu'il est posé, puis la grille de ses points de contrôle, comme avec F10.
        void Grille(Graphics g, float x0, float y0, int etape, float trace, float pose)
        {
            if (trace < 1) return;
            Func<PointF, PointF> ici = p => new PointF(x0 + p.X, y0 + p.Y);
            if (pose <= 0)
                using (var p = new Pen(new Color(Bleu, 0.5f), 0.8f))
                    foreach (var l in _d.Isos) g.DrawLines(p, l.Select(ici).ToArray());
            var q = _d.Points[etape];
            using (var p = new Pen(new Color(Bleu, 0.6f), 0.8f) { DashStyle = new DashStyle(0, 3, 3) })
                for (int i = 0; i < q.Length; i++)
                {
                    if ((i + 1) % _d.Rangee > 0) g.DrawLine(p, ici(q[i]), ici(q[i + 1]));
                    if (i + _d.Rangee < q.Length) g.DrawLine(p, ici(q[i]), ici(q[i + _d.Rangee]));
                }
        }

        /// La courbe tracée, et la surface qu'elle entoure une fois refermée.
        void Ligne(Graphics g, PointF[] points, float trace)
        {
            if (points.Length < 2) return;
            using (var c = new GraphicsPath())
            {
                c.AddLines(points);
                if (_d.Plein && trace >= 1) g.FillPath(new Color(Bleu, 0.12f), c);
                using (var p = new Pen(Bleu, 1.8f) { LineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round }) g.DrawPath(p, c);
            }
        }

        /// Le tracé a-t-il dépassé ce point ?
        static bool Passe(PointF[] courbe, PointF p, List<PointF> ligne)
        {
            int k = 0;
            for (int i = 1; i < courbe.Length; i++) if (Ecart(courbe[i], p) < Ecart(courbe[k], p)) k = i;
            return ligne.Count - 1 > k || k == 0;
        }

        static void Point(Graphics g, PointF p, bool tenu)
        {
            var r = tenu ? 4.5f : 3f;
            g.FillEllipse(tenu ? Bleu : Colors.White, p.X - r, p.Y - r, 2 * r, 2 * r);
            using (var s = new Pen(tenu ? Colors.White : Bleu, 1.4f)) g.DrawEllipse(s, p.X - r, p.Y - r, 2 * r, 2 * r);
        }

        static readonly float[] Fleche = { 0, 0, 0, 14.5f, 3.4f, 11.4f, 5.7f, 16.6f, 8.1f, 15.5f, 5.9f, 10.5f, 10.4f, 10.2f };

        static void Curseur(Graphics g, PointF p)
        {
            using (var c = new GraphicsPath())
            using (var s = new Pen(Colors.White, 1.2f) { LineJoin = PenLineJoin.Round })
            {
                c.AddLines(Enumerable.Range(0, Fleche.Length / 2).Select(i => new PointF(p.X + Fleche[2 * i], p.Y + Fleche[2 * i + 1])).ToArray());
                c.CloseFigure();
                g.FillPath(Color.FromArgb(25, 25, 27), c);
                g.DrawPath(s, c);
            }
        }
    }

    /// La carte : une fenêtre sans bord, qui ne prend jamais le clavier. Une seule à la fois.
    class CarteDemo : Form
    {
        const int Bord = 12;
        const double Attente = 0.5, Pas = 1 / 30.0;

        // -- quand elle s'ouvre et se ferme ---------------------------------------------------------------------------
        static UITimer _attente;
        static Control _case;
        static BoutonPalette _bouton;
        static CarteDemo _carte;
        static bool _devant;            // Rhino était au premier plan à l'ouverture

        /// La souris arrive sur un bouton. Rien n'est lu ni fabriqué avant la fin de l'attente.
        public static void Attendre(Control c, BoutonPalette b)
        {
            Fermer();
            _case = c;
            _bouton = b;
            if (_attente == null)
            {
                _attente = new UITimer { Interval = Attente };
                _attente.Elapsed += (s, e) => { try { _attente.Stop(); Ouvrir(); } catch (Exception ex) { Fermer(); Palette.Dire(ex); } };
            }
            _attente.Start();
        }

        /// La souris quitte le bouton, ou on clique. Sans effet si rien n'est ouvert.
        public static void Fermer()
        {
            _attente?.Stop();
            _case = null;
            var c = _carte;
            _carte = null;
            if (c == null) return;
            c._battement.Stop();
            c.Close();
            c._demo?.Dispose();
        }

        /// Toujours sur ce bouton, palette visible, Rhino pas passé derrière une autre application ? L'événement de sortie se perd parfois (palette fermée au
        /// clavier, défilement) : la carte vérifie elle-même.
        static bool Survole
        {
            get
            {
                var f = _case?.ParentWindow;
                return f != null && f.Visible && (!_devant || Application.Instance.IsActive) && Cadre(_case).Contains(Mouse.Position);
            }
        }

        static RectangleF Cadre(Control c) => new RectangleF(c.PointToScreen(PointF.Empty), new SizeF(c.Width, c.Height));

        static void Ouvrir()
        {
            _devant = false;
            if (!Survole) { Fermer(); return; }
            var c = new CarteDemo(_bouton);
            var bouton = Cadre(_case);
            var panneau = _case.FindParent<PalettePanneau>();
            var ecran = Screen.FromPoint(bouton.Center) ?? Screen.PrimaryScreen;
            c.Location = Point.Round(Placer(panneau == null ? bouton : Cadre(panneau), bouton, c.ClientSize, ecran.WorkingArea));
            _carte = c;
            _devant = Application.Instance.IsActive;
            c.Show();
            c._depart.Start();
            c._battement.Start();
        }

        /// Coin haut gauche de la carte : à côté de la palette, du côté où il y a le plus de place, sinon dessous ou dessus ; à défaut,
        /// à côté du bouton. Toujours entière dans l'écran, jamais sur le bouton.
        public static PointF Placer(RectangleF panneau, RectangleF bouton, SizeF carte, RectangleF ecran)
        {
            const float jeu = 8;
            Func<float, float, float, float> tenir = (v, min, max) => Math.Max(min, Math.Min(v, max));
            float x = tenir(bouton.Left, ecran.Left + jeu, ecran.Right - carte.Width - jeu), y = tenir(bouton.Top, ecran.Top + jeu, ecran.Bottom - carte.Height - jeu);
            foreach (var r in new[] { panneau, bouton })
            {
                PointF droite = new PointF(r.Right + jeu, y), gauche = new PointF(r.Left - jeu - carte.Width, y),
                    bas = new PointF(x, r.Bottom + jeu), haut = new PointF(x, r.Top - jeu - carte.Height);
                var aDroite = ecran.Right - r.Right >= r.Left - ecran.Left;
                foreach (var p in new[] { aDroite ? droite : gauche, aDroite ? gauche : droite, bas, haut })
                    if (p.X >= ecran.Left && p.Y >= ecran.Top && p.X + carte.Width <= ecran.Right && p.Y + carte.Height <= ecran.Bottom) return p;
            }
            return new PointF(x, y);
        }

        // -- ce qu'elle montre ----------------------------------------------------------------------------------------
        readonly DessinDemo _demo;
        readonly FormattedText _nom, _phrase, _menu;
        readonly Drawable _dessin = new Drawable();
        readonly UITimer _battement = new UITimer { Interval = Pas };
        readonly System.Diagnostics.Stopwatch _depart = new System.Diagnostics.Stopwatch();
        readonly Color _fond, _encre;

        public static bool Sombre => EncrePalette.Texte.ToHSB().B > 0.5f;

        public CarteDemo(BoutonPalette b)
        {
            WindowStyle = WindowStyle.None;
            ShowActivated = false;
            CanFocus = false;
            Topmost = true;
            ShowInTaskbar = false;
            Resizable = Maximizable = Minimizable = false;
            var sombre = Sombre;
            _encre = DessinDemo.Encre(sombre);
            _fond = sombre ? Color.FromArgb(43, 43, 45) : Color.FromArgb(246, 246, 246);
            BackgroundColor = _fond;
            var f = Palette.Fichier(Path.Combine("demos", b.Cle + ".txt"));
            if (File.Exists(f))
                try { _demo = new DessinDemo(f, sombre); }
                catch (Exception ex) { Palette.Dire(ex); }          // la carte garde le nom et la phrase
            var corps = SystemFonts.Default().Size;
            _nom = Texte(b.Nom, SystemFonts.Bold(corps + 1), 1);
            _phrase = Texte(b.Pose.Length > 0 ? char.ToUpper(b.Pose[0]) + b.Pose.Substring(1) : "", SystemFonts.Default(corps), 0.8f);
            _menu = Texte(b.Categorie.Length > 0 ? "Clic droit : catalogue et macros" : "", SystemFonts.Default(corps - 2), 0.55f);
            var textes = new[] { _nom, _phrase, _menu }.Where(t => t.Text.Length > 0).ToList();
            var l = _demo != null ? DonneesDemo.Largeur : (int)Math.Ceiling(textes.Max(t => t.Measure().Width));
            var h = textes.Sum(t => (int)Math.Ceiling(t.Measure().Height) + 3) - 3 + (_demo != null ? DonneesDemo.Hauteur + 8 : 0);
            ClientSize = new Size(l + 2 * Bord, h + 2 * Bord);
            _dessin.Paint += (s, e) => { try { Peindre(e.Graphics, textes); } catch (Exception) { } };     // sur Mac, elle fermerait Rhino
            Content = _dessin;
            _battement.Elapsed += (s, e) =>
            {
                try
                {
                    if (!Survole) Fermer();
                    else if (_demo != null) _dessin.Invalidate(new Rectangle(Bord, Bord, DonneesDemo.Largeur, DonneesDemo.Hauteur));
                }
                catch (Exception) { Fermer(); }
            };
        }

        FormattedText Texte(string t, Font police, float force) => new FormattedText
        {
            Text = t, Font = police, ForegroundBrush = new SolidBrush(new Color(_encre, force)), MaximumWidth = DonneesDemo.Largeur, Wrap = FormattedTextWrapMode.Word
        };

        void Peindre(Graphics g, List<FormattedText> textes)
        {
            g.AntiAlias = true;
            g.FillRectangle(_fond, 0, 0, Width, Height);
            float y = Bord;
            if (_demo != null)
            {
                _demo.Dessiner(g, Bord, Bord, (float)_depart.Elapsed.TotalSeconds, _fond);
                y += DonneesDemo.Hauteur + 8;
            }
            foreach (var t in textes)
            {
                g.DrawText(t, new PointF(Bord, y));
                y += (int)Math.Ceiling(t.Measure().Height) + 3;
            }
            using (var p = new Pen(new Color(_encre, 0.18f), 1)) g.DrawRectangle(p, 0.5f, 0.5f, Width - 1, Height - 1);
        }
    }
}
