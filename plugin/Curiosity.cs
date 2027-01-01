using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using Rhino;
using Rhino.Commands;
using Rhino.DocObjects;
using Rhino.Geometry;
using Rhino.Input;
using Rhino.Input.Custom;
using Rhino.PlugIns;

// Identifiant propre à Curiosity (0.3.0), distinct de ceux de gdl-rhino (0.1) et rhinotheque (0.2).
[assembly: Guid("5E341799-AAC3-4064-BEE1-029E7EEE0F94")]
[assembly: PlugInDescription(DescriptionType.Organization, "Bouchaud Architectes")]
[assembly: PlugInDescription(DescriptionType.WebSite, "https://github.com/hubbokobza-lab/curiosity")]
[assembly: PlugInDescription(DescriptionType.Email, "h.bokobza@bouchaudarchitectes.com")]

namespace Curiosity
{
    public partial class CuriosityPlugIn : PlugIn
    {
        public static CuriosityPlugIn Instance { get; private set; }
        public CuriosityPlugIn() { Instance = this; }

        /// Les poignées (CuriosityPoignees) se rallument d'elles-mêmes à l'annulation ou après PointsOn.
        /// Le plugin est chargé avec Rhino, pour la palette (Palette.cs) : dans un fichier rouvert, elles
        /// sont donc disponibles tout de suite. Chaque lancement de Rhino paie cette méthode : seulement des
        /// abonnements ; ni Python, ni réseau, ni ScriptPath (CuriosityDev : il irait lire le serveur).
        protected override LoadReturnCode OnLoad(ref string errorMessage)
        {
            var montre = System.Diagnostics.Stopwatch.StartNew();
            Rhino.DocObjects.Custom.CustomObjectGrips.RegisterGripsEnabler(CuriosityGrips.Enabler, typeof(CuriosityGrips));
            LienCourbes.Brancher();
            VeilleFenetres.Brancher();
            Palette.Brancher(this);
            Palette.Chargement = montre.Elapsed.TotalMilliseconds;
            return LoadReturnCode.Success;
        }

        /// Dossier python/ installé à côté du .rhp par le Package Manager.
        public static string PythonDir
        {
            get
            {
                var dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
                return Path.Combine(dir, "python");
            }
        }

        /// Plugin de développement : dossier du code choisi par CuriosityDev (fichier ~/.curiosity_dev),
        /// vide = code du paquet installé.
        static string FichierDev => Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.UserProfile), ".curiosity_dev");

        public static string DossierDev
        {
            get
            {
                try { return File.Exists(FichierDev) ? File.ReadAllText(FichierDev).Trim() : ""; }
                catch (IOException) { return ""; }
            }
            set
            {
                if (string.IsNullOrEmpty(value)) { if (File.Exists(FichierDev)) File.Delete(FichierDev); }
                else File.WriteAllText(FichierDev, value);
            }
        }

        /// Chemin d'un script : dossier de développement s'il est choisi, sinon python/rhino/ du paquet installé,
        /// sinon rhino/ du dépôt (plugin construit dans plugin/bin/ d'un dépôt).
        public static string ScriptPath(string script)
        {
            var dev = DossierDev;
            if (dev.Length > 0)
            {
                var p = Path.Combine(Miroir.De(dev), "rhino", script);   // serveur : copie locale tenue à jour
                if (File.Exists(p)) return p;
                RhinoApp.WriteLine("Curiosity : dossier de développement sans {0} ({1}), code du paquet utilisé.", script, dev);
            }
            var path = Path.Combine(PythonDir, "rhino", script);
            if (File.Exists(path)) return path;
            var dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            var depot = Path.GetFullPath(Path.Combine(dir, "..", "..", "rhino", script));
            return File.Exists(depot) ? depot : path;
        }

        /// Exécute un script Python. annulable : la pose ou la modification forme un seul pas de Ctrl+Z.
        /// Une commande ScriptRunner n'a pas d'enregistrement d'annulation à elle, et ce que fait le
        /// script lancé par _-RunPythonScript n'était pas annulable (Rhino 9) : on ouvre ici un
        /// enregistrement autour de toute l'exécution. BeginUndoRecord renvoie 0 si un enregistrement
        /// est déjà ouvert : rien à fermer alors.
        public static Result RunPython(string script, bool annulable)
        {
            var doc = RhinoDoc.ActiveDoc;
            uint rec = 0;
            if (annulable && doc != null)
            {
                try { rec = doc.BeginUndoRecord("Curiosity"); }
                catch (Exception) { rec = 0; }
            }
            try { return RunPython(script); }
            finally { if (rec != 0) doc.EndUndoRecord(rec); }
        }

        public static Result RunPython(string script)
        {
            var path = ScriptPath(script);
            if (!File.Exists(path))
            {
                RhinoApp.WriteLine("Curiosity : script introuvable ({0}). Réinstaller le paquet.", path);
                return Result.Failure;
            }
            if (!path.StartsWith(PythonDir))
                RhinoApp.WriteLine("Curiosity (développement) : code lu dans {0}", DossierDev.Length > 0 ? DossierDev : Path.GetDirectoryName(Path.GetDirectoryName(path)));
            return RhinoApp.RunScript("_-RunPythonScript \"" + path + "\"", false) ? Result.Success : Result.Failure;
        }
    }

    /// Curiosity : sans sélection, ouvre le catalogue d'objets ; avec un objet sélectionné, ses options.
    [CommandStyle(Style.ScriptRunner)]
    public class CuriosityCommand : Command
    {
        public override string EnglishName => "Curiosity";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl.py", true);
    }

    /// GDL : raccourci de la commande Curiosity, gardé pour l'habitude.
    [CommandStyle(Style.ScriptRunner)]
    public class GdlCommand : Command
    {
        public override string EnglishName => "GDL";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl.py", true);
    }

    /// CuriosityMurRideau : construit un mur-rideau (montants, traverses, panneaux) sur une surface.
    [CommandStyle(Style.ScriptRunner)]
    public class MurRideauCommand : Command
    {
        public override string EnglishName => "CuriosityMurRideau";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("mur_rideau.py");
    }

    /// CuriosityFenetre : pose une fenêtre dans un mur ou modifie celle qui est sélectionnée ; le trou suit.
    [CommandStyle(Style.ScriptRunner)]
    public class FenetreCommand : Command
    {
        public override string EnglishName => "CuriosityFenetre";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("fenetre.py", true);
    }

    /// CuriosityPorte : pose une porte dans un mur ou modifie celle qui est sélectionnée ; le trou suit.
    [CommandStyle(Style.ScriptRunner)]
    public class PorteCommand : Command
    {
        public override string EnglishName => "CuriosityPorte";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("porte.py", true);
    }

    /// CuriosityIFC : importe un fichier IFC en maillages rangés par classe, avec leurs propriétés (Rhino 8 et 9).
    [CommandStyle(Style.ScriptRunner)]
    public class IfcCommand : Command
    {
        public override string EnglishName => "CuriosityIFC";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl_ifc.py");
    }

    /// CuriosityMiseAJour : vérifie tout de suite la dernière version des objets sur GitHub.
    [CommandStyle(Style.ScriptRunner)]
    public class MiseAJourCommand : Command
    {
        public override string EnglishName => "CuriosityMiseAJour";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl_maj.py");
    }

    /// CuriosityDev : choisit le dossier dont le plugin lit le code Python (essais avant publication).
    /// Paquet = code installé ; Main, Recette ou une branche = dossiers du serveur de l'agence.
    [CommandStyle(Style.ScriptRunner)]
    public class DevCommand : Command
    {
        public override string EnglishName => "CuriosityDev";
        const string Serveur = "/Volumes/PartageBouchaud/04-PRODUCTION/HORSPISTE/HORSPISTE-BOA/En-cours/BRAINSTORM/IA/261204 curiosity";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            var actuel = CuriosityPlugIn.DossierDev;
            RhinoApp.WriteLine("Curiosity : code lu dans {0}", actuel.Length > 0 ? actuel : "le paquet installé");
            var go = new GetOption();
            go.SetCommandPrompt("Code à essayer");
            int paquet = go.AddOption("Paquet"), main = go.AddOption("Main"), recette = go.AddOption("Recette"),
                branche = go.AddOption("Branche"), autre = go.AddOption("Autre");
            if (go.Get() != GetResult.Option) return Result.Cancel;
            int i = go.OptionIndex();
            string dossier = "";
            if (i == main) dossier = Serveur;
            else if (i == recette) dossier = Path.Combine(Serveur, "branches", "recette");
            else if (i == branche || i == autre)
            {
                var gs = new GetString();
                gs.SetCommandPrompt(i == branche ? "Nom de la branche (escaliers, mur-rideau…)" : "Dossier du dépôt (contient rhino/ et gdl/)");
                if (gs.Get() != GetResult.String) return Result.Cancel;
                var t = gs.StringResult().Trim().Trim('"');
                if (t.StartsWith("~")) t = System.Environment.GetFolderPath(System.Environment.SpecialFolder.UserProfile) + t.Substring(1);
                dossier = i == branche ? Path.Combine(Serveur, "branches", t) : t;
            }
            if (dossier.Length > 0 && !File.Exists(Path.Combine(dossier, "rhino", "gdl.py")))
            {
                RhinoApp.WriteLine("Curiosity : pas de code Curiosity dans {0} (serveur monté ?).", dossier);
                return Result.Failure;
            }
            CuriosityPlugIn.DossierDev = dossier;
            RhinoApp.WriteLine("Curiosity : code lu désormais dans {0}", dossier.Length > 0 ? dossier : "le paquet installé");
            return Result.Success;
        }
    }

    /// CuriosityEscalier : escalier posé sur une ligne de foulée (courbe en plan, du bas vers le haut).
    /// L'escalier garde le lien vers sa courbe (rhino/gdl_lien.py) : quand on la modifie (points de contrôle,
    /// Gumball…), LienCourbes le régénère. Le calcul est en Python (rhino/escalier.py).
    [CommandStyle(Style.ScriptRunner)]
    public class EscalierCommand : Command
    {
        public override string EnglishName => "CuriosityEscalier";
        const string Section = "Curiosity";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            // Courbe déjà sélectionnée, sinon choix d'une courbe existante (consigne des générateurs :
            // on ne dessine pas dans la commande).
            var go = new GetObject();
            go.SetCommandPrompt("Ligne de foulée (courbe ouverte du modèle, du bas vers le haut)");
            go.GeometryFilter = ObjectType.Curve;
            go.SubObjectSelect = false;
            go.EnablePreSelect(true, true);
            if (go.Get() != GetResult.Object) return Result.Cancel;
            var oref = go.Object(0);
            var crv = oref.Curve();
            if (crv == null) return Result.Failure;
            doc.Objects.UnselectAll();

            doc.Strings.SetString(Section, "escalier_courbe", oref.ObjectId.ToString());
            doc.Strings.SetString(Section, "escalier_objet", "");
            CuriosityPlugIn.RunPython("escalier_cmd.py");
            var res = doc.Strings.GetValue(Section, "escalier_objet");
            doc.Strings.Delete(Section, "escalier_courbe");
            Guid oid;
            if (string.IsNullOrEmpty(res) || !Guid.TryParse(res, out oid)) return Result.Cancel;
            var obj = doc.Objects.FindId(oid) as InstanceObject;
            if (obj == null) return Result.Failure;

            doc.Views.Redraw();
            return Result.Success;
        }
    }

    /// Lien courbe -> objet généré (rhino/gdl_lien.py) : quand une courbe suivie est remplacée (points de
    /// contrôle, Gumball, Déplacer, Échelle, Annuler…), les objets qui en dépendent sont régénérés au
    /// premier moment libre. La liste des courbes suivies est dans doc.Strings (Curiosity/courbes_liees),
    /// tenue par Python : l'événement ne coûte qu'une recherche dans ce texte.
    /// La régénération n'est pas enregistrée dans l'annulation : Ctrl+Z annule la modification de la
    /// courbe, ce qui régénère l'objet à son tour ; Rétablir fait de même.
    static class LienCourbes
    {
        const string Section = "Curiosity";
        static readonly HashSet<Guid> AFaire = new HashSet<Guid>();
        static bool Planifie;

        public static void Brancher()
        {
            RhinoDoc.ReplaceRhinoObject += Remplace;
        }

        static void Remplace(object sender, RhinoReplaceObjectEventArgs e)
        {
            var doc = e.Document;
            if (doc == null) return;
            var index = doc.Strings.GetValue(Section, "courbes_liees");
            if (string.IsNullOrEmpty(index) || index.IndexOf(e.ObjectId.ToString(), StringComparison.OrdinalIgnoreCase) < 0) return;
            lock (AFaire) AFaire.Add(e.ObjectId);
            if (!Planifie)
            {
                Planifie = true;
                RhinoApp.Idle += Traiter;
            }
        }

        static void Traiter(object sender, EventArgs e)
        {
            RhinoApp.Idle -= Traiter;
            Planifie = false;
            var doc = RhinoDoc.ActiveDoc;
            string ids;
            lock (AFaire) { ids = string.Join(";", AFaire); AFaire.Clear(); }
            if (doc == null || ids.Length == 0) return;
            doc.Strings.SetString(Section, "courbes_modifiees", ids);
            var avant = doc.UndoRecordingEnabled;
            doc.UndoRecordingEnabled = false;
            try { CuriosityPlugIn.RunPython("gdl_lien_maj.py"); }
            finally { doc.UndoRecordingEnabled = avant; }
        }
    }

    /// CuriosityRegenerer : régénère tous les objets dont la courbe a changé depuis leur pose (fichier modifié
    /// sans le plugin chargé, Rhino 7…), et signale ceux dont la courbe a été supprimée.
    [CommandStyle(Style.ScriptRunner)]
    public class RegenererCommand : Command
    {
        public override string EnglishName => "CuriosityRegenerer";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            doc.Strings.SetString("Curiosity", "courbes_modifiees", "");
            return CuriosityPlugIn.RunPython("gdl_lien_maj.py", true);
        }
    }
}
