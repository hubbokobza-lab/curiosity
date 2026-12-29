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
    public class CuriosityPlugIn : PlugIn
    {
        public static CuriosityPlugIn Instance { get; private set; }
        public CuriosityPlugIn() { Instance = this; }

        /// Les poignées (CuriosityPoignees) se rallument d'elles-mêmes à l'annulation ou après PointsOn.
        /// Pas de chargement au démarrage : dans un fichier rouvert, elles reviennent dès la première
        /// commande Curiosity.
        protected override LoadReturnCode OnLoad(ref string errorMessage)
        {
            Rhino.DocObjects.Custom.CustomObjectGrips.RegisterGripsEnabler(CuriosityGrips.Enabler, typeof(CuriosityGrips));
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
        static string FichierDev => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".curiosity_dev");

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
                var p = Path.Combine(dev, "rhino", script);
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
                RhinoApp.WriteLine("Curiosity (développement) : code lu dans {0}", Path.GetDirectoryName(Path.GetDirectoryName(path)));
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
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("fenetre.py");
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
                if (t.StartsWith("~")) t = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile) + t.Substring(1);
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
    /// L'escalier garde un lien d'Historique avec la courbe : quand on la modifie (points de contrôle,
    /// Gumball…), il se recalcule. Le calcul est en Python (rhino/escalier.py), comme les autres objets.
    [CommandStyle(Style.ScriptRunner)]
    public class EscalierCommand : Command
    {
        public override string EnglishName => "CuriosityEscalier";
        const string Section = "Curiosity";
        const int VersionHistorique = 1;

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            // Courbe déjà sélectionnée, sinon choix d'une courbe du modèle, ou dessin d'une nouvelle courbe.
            var go = new GetObject();
            go.SetCommandPrompt("Ligne de foulée (courbe ouverte du modèle, du bas vers le haut)");
            go.GeometryFilter = ObjectType.Curve;
            go.SubObjectSelect = false;
            go.EnablePreSelect(true, true);
            int optPoly = go.AddOption("DessinerPolyligne");
            int optCourbe = go.AddOption("DessinerCourbe");
            ObjRef oref = null;
            var r = go.Get();
            if (r == GetResult.Object) oref = go.Object(0);
            else if (r == GetResult.Option)
            {
                var avant = doc.Objects.MostRecentObject();
                var cmd = go.OptionIndex() == optPoly ? "_Polyline" : "_InterpCrv";
                RhinoApp.WriteLine("Curiosity : dessinez la ligne de foulée du bas vers le haut.");
                RhinoApp.RunScript(cmd, false);
                var dernier = doc.Objects.MostRecentObject();
                if (dernier == null || (avant != null && dernier.Id == avant.Id) || !(dernier.Geometry is Curve))
                    return Result.Cancel;
                oref = new ObjRef(dernier);
            }
            else return Result.Cancel;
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

            // L'objet posé par Python est remplacé par le même, enregistré avec l'Historique.
            var hist = new HistoryRecord(this, VersionHistorique);
            hist.SetObjRef(0, oref);
            var attrs = obj.Attributes.Duplicate();
            var idx = obj.InstanceDefinition.Index;
            var xf = obj.InstanceXform;
            doc.Objects.Delete(obj, true);
            var nid = doc.Objects.AddInstanceObject(idx, xf, attrs, hist, false);
            if (nid == Guid.Empty) return Result.Failure;
            if (!Rhino.ApplicationSettings.HistorySettings.UpdateEnabled)
                RhinoApp.WriteLine("Curiosity : la mise à jour de l'Historique est désactivée ; l'escalier ne suivra pas la courbe.");
            doc.Views.Redraw();
            return Result.Success;
        }

        // -- Historique : la ligne de foulée a changé -----------------------------------------
        static readonly HashSet<Guid> AFaire = new HashSet<Guid>();
        static bool Planifie;

        protected override bool ReplayHistory(ReplayHistoryData replay)
        {
            var oref = replay.GetRhinoObjRef(0);
            var crv = oref?.Curve();
            if (crv == null) return false;
            foreach (var r in replay.Results)
            {
                var io = r.ExistingObject as InstanceObject;
                if (io == null) continue;
                // le bloc suit le départ de la courbe tout de suite ; sa géométrie est recalculée
                // ensuite par Python, dans la même définition (l'objet et son historique restent)
                var xf = Transform.Translation(new Vector3d(crv.PointAtStart));
                r.UpdateToInstanceReferenceGeometry(new InstanceReferenceGeometry(io.InstanceDefinition.Id, xf), io.Attributes);
            }
            lock (AFaire) AFaire.Add(oref.ObjectId);
            if (!Planifie)
            {
                Planifie = true;
                RhinoApp.Idle += Recalculer;
            }
            return true;
        }

        static void Recalculer(object sender, EventArgs e)
        {
            RhinoApp.Idle -= Recalculer;
            Planifie = false;
            var doc = RhinoDoc.ActiveDoc;
            string ids;
            lock (AFaire)
            {
                ids = string.Join(";", AFaire);
                AFaire.Clear();
            }
            if (doc == null || ids.Length == 0) return;
            doc.Strings.SetString(Section, "escaliers_maj", ids);
            CuriosityPlugIn.RunPython("escalier_maj.py");
        }
    }
}
