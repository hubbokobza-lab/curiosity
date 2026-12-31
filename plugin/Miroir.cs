using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using Rhino;

namespace Curiosity
{
    /// Copie locale du code quand CuriosityDev lit un partage réseau. Chaque commande relit tous les modules Python : 3 à 5 s
    /// sur le serveur de l'agence, moins de 0,1 s en local. À chaque lancement, seuls les fichiers dont la taille ou la date a
    /// changé sont recopiés. Sans effet pour le paquet installé ou un dossier du poste. Serveur absent : la dernière copie sert.
    static class Miroir
    {
        static readonly string[] Dossiers = { "rhino", "gdl", "data" };
        static string dernier = "";
        static DateTime verifie = DateTime.MinValue;

        static string Base => Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData), "Curiosity", "code-dev");

        public static bool Reseau(string dossier)
        {
            if (dossier.StartsWith("/Volumes/") || dossier.StartsWith("\\\\") || dossier.StartsWith("//")) return true;
            if (dossier.Length < 2 || dossier[1] != ':') return false;
            try { return new DriveInfo(dossier.Substring(0, 1)).DriveType == DriveType.Network; }
            catch (Exception) { return false; }
        }

        /// Dossier local à jour qui remplace « source », ou « source » si la copie est impossible.
        public static string De(string source)
        {
            if (!Reseau(source)) return source;
            var copie = Path.Combine(Base, Nom(source));
            // La vérification prend 1 à 2 s sur le serveur : au plus une toutes les 30 s.
            if (dernier == source && (DateTime.UtcNow - verifie).TotalSeconds < 30 && Complet(copie)) return copie;
            try
            {
                if (!File.Exists(Path.Combine(source, "rhino", "gdl.py"))) return Complet(copie) ? copie : source;
                if (!Complet(copie)) RhinoApp.WriteLine("Curiosity (développement) : première copie du code sur ce poste, une seule fois...");
                int n = Synchroniser(source, copie);
                if (n > 0) RhinoApp.WriteLine("Curiosity (développement) : {0} fichiers mis à jour depuis {1}", n, source);
                dernier = source;
                verifie = DateTime.UtcNow;
                return copie;
            }
            catch (Exception ex)      // copie à moitié faite : lire le code sur le serveur, lent mais juste
            {
                RhinoApp.WriteLine("Curiosity (développement) : copie locale du code impossible ({0}).", ex.Message);
                return source;
            }
        }

        static bool Complet(string copie) => File.Exists(Path.Combine(copie, "source.txt"));   // écrit en dernier

        /// Nom lisible et propre à chaque dossier : « recette-1a2b3c4d ».
        static string Nom(string source)
        {
            uint h = 2166136261;
            foreach (var c in source) h = (h ^ c) * 16777619;
            return Path.GetFileName(source.TrimEnd('/', '\\')).Replace(' ', '-') + "-" + h.ToString("x8");
        }

        public static int Synchroniser(string source, string copie)
        {
            var aCopier = new List<KeyValuePair<FileInfo, string>>();
            foreach (var d in Dossiers)
            {
                var s = new DirectoryInfo(Path.Combine(source, d));
                if (s.Exists) Comparer(s, Path.Combine(copie, d), aCopier);
            }
            Parallel.ForEach(aCopier, new ParallelOptions { MaxDegreeOfParallelism = 8 }, c =>
            {
                c.Key.CopyTo(c.Value, true);
                File.SetLastWriteTimeUtc(c.Value, c.Key.LastWriteTimeUtc);
            });
            File.WriteAllText(Path.Combine(copie, "source.txt"), source);   // gdl_lib.racine_source : où sont hsf/ et editeurs/
            return aCopier.Count;
        }

        static void Comparer(DirectoryInfo source, string copie, List<KeyValuePair<FileInfo, string>> aCopier)
        {
            Directory.CreateDirectory(copie);
            var presents = new HashSet<string>(StringComparer.Ordinal);
            foreach (var f in source.GetFiles())
            {
                if (f.Name.StartsWith(".") || f.Extension == ".pyc") continue;
                presents.Add(f.Name);
                var ici = new FileInfo(Path.Combine(copie, f.Name));
                if (ici.Exists && ici.Length == f.Length && Math.Abs((ici.LastWriteTimeUtc - f.LastWriteTimeUtc).TotalSeconds) < 2) continue;
                aCopier.Add(new KeyValuePair<FileInfo, string>(f, ici.FullName));
            }
            foreach (var f in Directory.GetFiles(copie))      // module retiré ou renommé : ne plus l'importer
                if (!presents.Contains(Path.GetFileName(f))) File.Delete(f);
            foreach (var d in source.GetDirectories())
                if (d.Name != "__pycache__" && !d.Name.StartsWith(".")) Comparer(d, Path.Combine(copie, d.Name), aCopier);
        }
    }
}
