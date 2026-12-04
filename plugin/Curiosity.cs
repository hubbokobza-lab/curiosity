using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using Rhino;
using Rhino.Commands;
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

        public static Result RunPython(string script)
        {
            var path = Path.Combine(PythonDir, "rhino", script);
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

    /// CuriosityMurRideau : construit un mur-rideau (montants, traverses, panneaux) sur une surface.
    [CommandStyle(Style.ScriptRunner)]
    public class MurRideauCommand : Command
    {
        public override string EnglishName => "CuriosityMurRideau";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("mur_rideau.py");
    }

    /// CuriosityMiseAJour : vérifie tout de suite la dernière version des objets sur GitHub.
    [CommandStyle(Style.ScriptRunner)]
    public class MiseAJourCommand : Command
    {
        public override string EnglishName => "CuriosityMiseAJour";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => CuriosityPlugIn.RunPython("gdl_maj.py");
    }
}
