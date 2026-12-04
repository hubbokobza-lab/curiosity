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

        /// Dossier python/ installé à côté du .rhp par le Package Manager.
        public static string PythonDir
        {
            get
            {
                var dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
                return Path.Combine(dir, "python");
            }
        }

        /// Chemin d'un script : python/rhino/ du paquet installé, sinon rhino/ du dépôt
        /// (plugin de développement chargé depuis plugin/bin/).
        public static string ScriptPath(string script)
        {
            var path = Path.Combine(PythonDir, "rhino", script);
            if (File.Exists(path)) return path;
            var dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            var dev = Path.GetFullPath(Path.Combine(dir, "..", "..", "rhino", script));
            return File.Exists(dev) ? dev : path;
        }

        public static Result RunPython(string script)
        {
            var path = ScriptPath(script);
            if (!File.Exists(path))
            {
                RhinoApp.WriteLine("Curiosity : script introuvable ({0}). Réinstaller le paquet.", path);
                return Result.Failure;
            }
            return RhinoApp.RunScript("_-RunPythonScript \"" + path + "\"", false) ? Result.Success : Result.Failure;
        }
    }

    /// Curiosity : sans sélection, ouvre le catalogue d'objets ; avec un objet sélectionné, ses options.
    [CommandStyle(Style.ScriptRunner)]
    public class CuriosityCommand : Command
    {
        public override string EnglishName => "Curiosity";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl.py");
    }

    /// GDL : raccourci de la commande Curiosity, gardé pour l'habitude.
    [CommandStyle(Style.ScriptRunner)]
    public class GdlCommand : Command
    {
        public override string EnglishName => "GDL";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl.py");
    }

    /// CuriosityMiseAJour : vérifie tout de suite la dernière version des objets sur GitHub.
    [CommandStyle(Style.ScriptRunner)]
    public class MiseAJourCommand : Command
    {
        public override string EnglishName => "CuriosityMiseAJour";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl_maj.py");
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
            var go = new GetObject();
            go.SetCommandPrompt("Ligne de foulée de l'escalier (courbe en plan, dessinée du bas vers le haut)");
            go.GeometryFilter = ObjectType.Curve;
            go.SubObjectSelect = false;
            if (go.Get() != GetResult.Object) return Result.Cancel;
            var oref = go.Object(0);
            var crv = oref.Curve();
            if (crv == null) return Result.Failure;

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
