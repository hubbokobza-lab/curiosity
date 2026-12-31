// Essai des démonstrations de la palette hors de Rhino : voir tools/voir_demos.py.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Eto.Drawing;
using Eto.Forms;

namespace Curiosity
{
    /// Doublure du plugin : la palette n'y prend que le dossier du code.
    public partial class CuriosityPlugIn : Rhino.PlugIns.PlugIn
    {
        public static string PythonDir => Environment.GetEnvironmentVariable("CURIOSITY_CODE");
        public static Rhino.Commands.Result RunPython(string script, bool ecrit = false) => Rhino.Commands.Result.Success;
    }

    static class Programme
    {
        [STAThread]
        static int Main(string[] a)
        {
            System.Runtime.Loader.AssemblyLoadContext.Default.Resolving += (c, n) =>      // RhinoCommon : celui de Rhino, lu sur place
            {
                var f = Path.Combine(Environment.GetEnvironmentVariable("CURIOSITY_RHINO_DLL"), n.Name + ".dll");
                return File.Exists(f) ? c.LoadFromAssemblyPath(f) : null;
            };
            return Lancer(a);
        }

        static int Lancer(string[] a)
        {
            var app = new Application(new Eto.Mac.Platform());
            if (a[0] == "images") return Images(a[1], a[2]);
            if (a[0] == "planche") return Planche(a[1], a[2]);
            if (a[0] == "places") return Places();
            if (a[0] == "carte") return Carte(app, a[1], a[2]);
            return 1;
        }

        static object Champ(Type t, string nom, object o = null) =>
            t.GetField(nom, BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Static | BindingFlags.Instance).GetValue(o);

        /// La vraie palette, posée de façon que le bouton soit sous la souris, qu'on ne déplace pas. L'entrée et la sortie de la souris
        /// sont simulées ; l'attente, l'ouverture, le placement, le dessin et la fermeture sont ceux du plugin. Six secondes.
        static UITimer _guet;       // retenu ici : une variable locale serait ramassée en cours d'essai

        static int Carte(Application app, string cle, string dossier)
        {
            int fautes = 0;
            // La carte lit la vraie souris et le vrai premier plan, et se ferme quand l'un ou l'autre s'en va, comme prévu : si quelqu'un se sert
            // du poste pendant l'essai, celui-ci ne prouve rien.
            var bouge = "";
            var montre = System.Diagnostics.Stopwatch.StartNew();
            Func<string> etat = () => "";
            Action<bool, string> dire = (ok, x) => { Console.WriteLine((ok ? "bon     " : "DÉFAUT  ") + x + " [" + montre.ElapsedMilliseconds + " ms]"); if (!ok) { fautes++; Console.WriteLine("        " + etat()); } };
            app.Initialized += async (s, e) =>
            {
                try
                {
                    var repos = Mouse.Position;
                    for (int calme = 0; calme < 30; calme++)        // trois secondes sans que la souris bouge
                    {
                        await System.Threading.Tasks.Task.Delay(100);
                        if (Mouse.Position != repos) { repos = Mouse.Position; calme = 0; }
                    }
                    var etaitDevant = false;
                    _guet = new UITimer { Interval = 0.01 };
                    _guet.Elapsed += (s2, e2) => { if (bouge == "" && Mouse.Position != repos) bouge = "souris " + repos + " -> " + Mouse.Position + " à " + montre.ElapsedMilliseconds + " ms";
                        var devant = Champ(typeof(CarteDemo), "_carte") != null && (bool)Champ(typeof(CarteDemo), "_devant");
                        if (bouge == "" && etaitDevant && !Application.Instance.IsActive) bouge = "autre application passée devant à " + montre.ElapsedMilliseconds + " ms";
                        etaitDevant = devant; };
                    _guet.Start();
                    var palette = new PalettePanneau();
                    var f = new Form { Title = "Essai de la palette", Content = palette, ClientSize = new Size(92, 420), ShowActivated = false, Topmost = true };
                    f.Show();
                    await System.Threading.Tasks.Task.Delay(300);
                    var cases = ((List<Control>)Champ(typeof(PalettePanneau), "_elements", palette)).OfType<CasePalette>().ToList();
                    var c = cases.First(x => ((BoutonPalette)Champ(typeof(CasePalette), "_b", x)).Cle == cle);
                    Action<Control, string> souris = (x, nom) => typeof(CasePalette).GetMethod(nom, BindingFlags.NonPublic | BindingFlags.Instance)
                        .Invoke(x, new object[] { new MouseEventArgs(nom == "OnMouseDown" ? MouseButtons.Primary : MouseButtons.None, Keys.None, new PointF(5, 5)) });
                    Func<CarteDemo> carte = () => (CarteDemo)Champ(typeof(CarteDemo), "_carte");
                    Func<int, System.Threading.Tasks.Task> attendre = ms => System.Threading.Tasks.Task.Delay(ms);
                    var ecart = Mouse.Position - (c.PointToScreen(PointF.Empty) + new SizeF(c.Width / 2f, c.Height / 2f));
                    f.Location = Point.Round(new PointF(f.Location.X + ecart.X, f.Location.Y + ecart.Y));
                    await attendre(200);
                    etat = () => string.Format("bouton {0},{1} ; souris {2} ; fenêtre visible {3} ; application active {4} ; dérangé « {5} »",
                        c.PointToScreen(PointF.Empty), c.Size, Mouse.Position, f.Visible, Application.Instance.IsActive, bouge);
                    var place = new RectangleF(c.PointToScreen(PointF.Empty), new SizeF(c.Width, c.Height));
                    if (!place.Contains(Mouse.Position))        // au bord d'un écran, macOS retient la fenêtre
                    {
                        if (bouge == "") bouge = "le bouton, " + place + ", n'a pas pu être mis sous la souris, " + Mouse.Position;
                        fautes++;
                        return;
                    }
                    foreach (var x in cases) { souris(x, "OnMouseEnter"); await attendre(30); souris(x, "OnMouseLeave"); }
                    dire(carte() == null, "passage rapide sur les boutons : aucune carte");
                    souris(c, "OnMouseEnter");
                    await attendre(350);
                    dire(carte() == null, "0,35 s : pas encore de carte");
                    var m = System.Diagnostics.Stopwatch.StartNew();
                    while (carte() == null && m.ElapsedMilliseconds < 1500) await attendre(10);
                    dire(carte() != null, "carte ouverte après " + (350 + m.ElapsedMilliseconds) + " ms");
                    if (carte() == null) return;
                    await attendre(100);
                    dire(!carte().HasFocus, "la carte ne prend pas le clavier");
                    var r = new RectangleF(carte().Location, carte().Size);
                    dire(!r.Intersects(new RectangleF(f.Location, f.Size)), "carte hors de la palette : " + r + ", palette " + new RectangleF(f.Location, f.Size));
                    dire(Screen.FromPoint(r.Center).WorkingArea.Contains(r), "carte entière dans l'écran");
                    dire(c.ToolTip == null || c.ToolTip == "", "infobulle du système remplacée");
                    Console.WriteLine("REGION {0:0},{1:0},{2:0},{3:0}", Math.Min(r.Left, f.Location.X) - 10, Math.Min(r.Top, f.Location.Y) - 10,
                        r.Width + f.Width + 40, Math.Max(r.Height, f.Height) + 20);
                    Console.Out.Flush();
                    await attendre(3600);
                    dire(carte() != null, "carte encore ouverte, une boucle plus loin");
                    souris(c, "OnMouseDown");
                    dire(carte() == null, "clic : carte fermée");
                    souris(c, "OnMouseEnter");
                    await attendre(700);
                    var ouverte = carte() != null;
                    f.Location += new Size(150, 0);     // le bouton s'en va sans événement de sortie
                    await attendre(150);
                    dire(ouverte && carte() == null, "bouton parti sans événement : carte fermée seule");
                }
                catch (Exception ex) { Console.WriteLine(ex); fautes++; }
                finally
                {
                    if (bouge != "") Console.WriteLine("ESSAI DÉRANGÉ (" + bouge + ")" + (fautes > 0 ? " : résultat sans valeur, à refaire" : ""));
                    Console.Out.Flush();
                    Environment.Exit(fautes == 0 ? 0 : bouge != "" ? 2 : 1);        // sur Mac, app.Quit() finirait ici avec le code 0
                }
            };
            app.Run();
            return fautes;
        }

        /// Placement de la carte, sans fenêtre : écrans, palettes et boutons au hasard.
        static int Places()
        {
            var h = new Random(3);
            int fautes = 0, dessus = 0;
            for (int i = 0; i < 100000; i++)
            {
                var ecran = new RectangleF(h.Next(-2000, 2000), h.Next(-500, 500), h.Next(1024, 3000), h.Next(700, 1600));
                var p = new RectangleF(0, 0, h.Next(44, (int)ecran.Width), h.Next(44, (int)ecran.Height));
                p.Location = new PointF(ecran.Left + h.Next(0, (int)(ecran.Width - p.Width) + 1), ecran.Top + h.Next(0, (int)(ecran.Height - p.Height) + 1));
                var b = new RectangleF(p.Left + h.Next(0, (int)p.Width - 36), p.Top + h.Next(0, (int)p.Height - 36), 36, 36);
                var c = new RectangleF(CarteDemo.Placer(p, b, new SizeF(344, 290), ecran), new SizeF(344, 290));
                if (!ecran.Contains(c) || c.Intersects(b)) fautes++;
                if (c.Intersects(p)) dessus++;
            }
            Console.WriteLine("placement : 100000 cas, {0} hors de l'écran ou sur le bouton, {1} sur la palette faute de place", fautes, dessus);
            return fautes;
        }

        /// Chaque image du mouvement, sur les deux fonds, dessinée par le code de la carte. Mesure aussi la lecture et le dessin.
        /// Une ligne par démonstration du dossier demos (celui de la palette, ou un autre), clair puis sombre : tracé, objet posé, point tiré, types.
        static int Planche(string demos, string sortie)
        {
            const int marge = 6, l = DonneesDemo.Largeur + marge, h = DonneesDemo.Hauteur + marge;
            var fichiers = Directory.GetFiles(demos, "*.txt").OrderBy(f => f).ToArray();
            var temps = new[] { 1.2f, 1.9f, 3.25f, 3.95f, 4.5f, 5.05f };
            foreach (var sombre in new[] { false, true })
                using (var b = new Bitmap(l * temps.Length, h * fichiers.Length, PixelFormat.Format32bppRgba))
                {
                    var fond = sombre ? Color.FromArgb(43, 43, 45) : Color.FromArgb(246, 246, 246);
                    using (var g = new Graphics(b))
                    {
                        g.AntiAlias = true;
                        g.FillRectangle(sombre ? Colors.Black : Colors.White, 0, 0, b.Width, b.Height);
                        for (int i = 0; i < fichiers.Length; i++)
                            using (var d = new DessinDemo(fichiers[i], sombre))
                                for (int k = 0; k < temps.Length; k++)
                                {
                                    g.FillRectangle(fond, k * l, i * h, DonneesDemo.Largeur, DonneesDemo.Hauteur);
                                    if (temps[k] < d.Duree - 0.35f) d.Dessiner(g, k * l, i * h, temps[k], fond);
                                }
                    }
                    b.Save(Path.Combine(sortie, sombre ? "planche-sombre.png" : "planche-clair.png"), ImageFormat.Png);
                }
            return 0;
        }

        static int Images(string cle, string dossier)
        {
            foreach (var sombre in new[] { false, true })
            {
                var m = System.Diagnostics.Stopwatch.StartNew();
                using (var d = new DessinDemo(Palette.Fichier(Path.Combine("demos", cle + ".txt")), sombre))
                {
                    var fond = sombre ? Color.FromArgb(43, 43, 45) : Color.FromArgb(246, 246, 246);
                    double lecture = m.Elapsed.TotalMilliseconds, pire = 0, somme = 0;
                    int n = (int)Math.Round(d.Duree * 30);
                    for (int i = 0; i < n; i++)
                        using (var b = new Bitmap(DonneesDemo.Largeur * 2, DonneesDemo.Hauteur * 2, PixelFormat.Format32bppRgba))
                        {
                            m.Restart();
                            using (var g = new Graphics(b))
                            {
                                g.AntiAlias = true;
                                g.ScaleTransform(2);
                                g.FillRectangle(fond, 0, 0, DonneesDemo.Largeur, DonneesDemo.Hauteur);
                                d.Dessiner(g, 0, 0, i / 30f, fond);
                            }
                            var t = m.Elapsed.TotalMilliseconds;
                            if (i > 0) { pire = Math.Max(pire, t); somme += t; }
                            b.Save(Path.Combine(dossier, string.Format("{0}-{1:000}.png", sombre ? "sombre" : "clair", i)), ImageFormat.Png);
                        }
                    Console.WriteLine("{0} : lecture {1:0} ms ; dessin {2:0.0} ms en moyenne, {3:0.0} au pire", sombre ? "sombre" : "clair", lecture, somme / (n - 1), pire);
                }
            }
            return 0;
        }
    }
}
