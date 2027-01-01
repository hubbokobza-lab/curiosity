using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace Curiosity
{
    /// Un bouton de la palette (rhino/palette/boutons.txt) ; Cle vide : trait de séparation.
    public class BoutonPalette
    {
        public string Cle = "", Commande = "", Nom = "", Pose = "", Categorie = "";
    }

    /// Une macro, vue du menu : son nom et le bouton où la ranger. Les réglages ne sont lus que par Python.
    public class MacroPalette
    {
        public string Bouton = "", Nom = "";
    }

    /// Un tracé d'icône : suite d'opérations M, L, C (coordonnées absolues) et Z ; Appui : trait estompé, la géométrie
    /// sur laquelle l'outil se pose.
    public class TracePalette
    {
        public bool Appui;
        public readonly List<KeyValuePair<char, float[]>> Operations = new List<KeyValuePair<char, float[]>>();
    }

    /// Lecture des fichiers de la palette, sans Rhino ni Eto. Les icônes sont des SVG réduits à des <path> en M L H V C Z
    /// absolus, sur une grille de 20 : tracés par la palette dans la couleur du texte, donc nets à toute échelle et lisibles
    /// sur fond clair ou sombre. tools/test_palette.py refuse un SVG qui sort de ce sous-ensemble.
    public static class DonneesPalette
    {
        static IEnumerable<string[]> Lignes(string chemin, int champs)
        {
            foreach (var brute in File.ReadAllLines(chemin, Encoding.UTF8))
            {
                var l = brute.Trim();
                if (l.Length == 0 || l[0] == '#') continue;
                if (l.StartsWith("---")) { yield return new string[0]; continue; }
                var t = l.Split(new[] { '|' }, champs);
                for (int i = 0; i < t.Length; i++) t[i] = t[i].Trim();
                yield return t;
            }
        }

        /// Liens d'aide (rhino/palette/aide.txt) : libellé, nom en ligne de commande, adresse.
        public static List<string[]> Aide(string chemin)
        {
            var r = new List<string[]>();
            foreach (var t in Lignes(chemin, 3))
                if (t.Length == 3 && t[2].StartsWith("https://")) r.Add(t);
            return r;
        }

        public static List<BoutonPalette> Boutons(string chemin)
        {
            var r = new List<BoutonPalette>();
            foreach (var t in Lignes(chemin, 5))
                if (t.Length == 0) r.Add(new BoutonPalette());
                else if (t.Length >= 3)
                    r.Add(new BoutonPalette { Cle = t[0], Commande = t[1], Nom = t[2], Pose = t.Length > 3 ? t[3] : "", Categorie = t.Length > 4 ? t[4] : "" });
            return r;
        }

        /// Bouton d'une macro écrite avec la clé « dispositions », retirée en 0.5.3 (de même dans gdl_palette.bouton_macro).
        static string Famille(string outil)
        {
            switch (outil)
            {
                case "emprise:cadres": return "cadres";
                case "emprise:vegetation": return "vegetation";
                case "emprise:luminaires": return "luminaires";
                default: return "mobilier";
            }
        }

        /// Macros du paquet puis de l'utilisateur ; à nom égal, celle de l'utilisateur l'emporte (comme gdl_palette.macros).
        public static List<MacroPalette> Macros(string livrees, string miennes)
        {
            var r = new List<MacroPalette>();
            foreach (var f in new[] { livrees, miennes })
            {
                if (!File.Exists(f)) continue;
                foreach (var t in Lignes(f, 4))
                {
                    if (t.Length < 3 || t[1].Length == 0) continue;
                    r.RemoveAll(m => string.Equals(m.Nom, t[1], StringComparison.CurrentCultureIgnoreCase));
                    r.Add(new MacroPalette { Bouton = t[0] == "dispositions" ? Famille(t[2]) : t[0], Nom = t[1] });
                }
            }
            return r;
        }

        static readonly Regex Balise = new Regex("<path\\b[^>]*>"), D = new Regex("\\bd=\"([^\"]*)\""),
            Jeton = new Regex("[A-Za-z]|-?[0-9]*\\.?[0-9]+");

        public static List<TracePalette> Icone(string svg)
        {
            var r = new List<TracePalette>();
            foreach (Match b in Balise.Matches(svg))
            {
                var t = new TracePalette { Appui = b.Value.Contains("opacity=") };
                var jetons = Jeton.Matches(D.Match(b.Value).Groups[1].Value);
                char op = 'M';
                float x = 0, y = 0;
                int i = 0;
                Func<float> n = () => float.Parse(jetons[i++].Value, NumberStyles.Float, CultureInfo.InvariantCulture);
                while (i < jetons.Count)
                {
                    if (char.IsLetter(jetons[i].Value[0])) op = jetons[i++].Value[0];
                    switch (op)
                    {
                        case 'Z': Ajouter(t, 'Z'); break;
                        case 'H': x = n(); Ajouter(t, 'L', x, y); break;
                        case 'V': y = n(); Ajouter(t, 'L', x, y); break;
                        case 'M': case 'L':
                            x = n(); y = n(); Ajouter(t, op, x, y);
                            op = 'L';           // des coordonnées qui suivent sans lettre prolongent la ligne
                            break;
                        case 'C':
                            float a = n(), c = n(), d = n(), e = n();
                            x = n(); y = n(); Ajouter(t, 'C', a, c, d, e, x, y);
                            break;
                        default: throw new FormatException("Icône : opération « " + op + " » non prévue");
                    }
                }
                r.Add(t);
            }
            return r;
        }

        static void Ajouter(TracePalette t, char op, params float[] v)
        {
            t.Operations.Add(new KeyValuePair<char, float[]>(op, v));
        }
    }
}
