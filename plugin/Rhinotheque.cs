using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using Rhino;
using Rhino.Commands;
using Rhino.PlugIns;

// Nouvel identifiant depuis le passage de gdl-rhino à Rhinothèque (0.2.0) : les deux paquets ne se confondent pas.
[assembly: Guid("59BE4716-3709-4101-8148-EEB9C248A2A7")]
[assembly: PlugInDescription(DescriptionType.Organization, "Bouchaud Architectes")]
[assembly: PlugInDescription(DescriptionType.WebSite, "https://github.com/hubbokobza-lab/rhinotheque")]
[assembly: PlugInDescription(DescriptionType.Email, "h.bokobza@bouchaudarchitectes.com")]

namespace Rhinotheque
{
    public class RhinothequePlugIn : PlugIn
    {
        public static RhinothequePlugIn Instance { get; private set; }
        public RhinothequePlugIn() { Instance = this; }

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
                RhinoApp.WriteLine("Rhinothèque : script introuvable ({0}). Réinstaller le paquet.", path);
                return Result.Failure;
            }
            return RhinoApp.RunScript("_-RunPythonScript \"" + path + "\"", false) ? Result.Success : Result.Failure;
        }
    }

    /// Rhinotheque : sans sélection, ouvre le catalogue d'objets ; avec un objet sélectionné, ses options.
    [CommandStyle(Style.ScriptRunner)]
    public class RhinothequeCommand : Command
    {
        public override string EnglishName => "Rhinotheque";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => RhinothequePlugIn.RunPython("gdl.py");
    }

    /// GDL : raccourci de la commande Rhinotheque, gardé pour l'habitude.
    [CommandStyle(Style.ScriptRunner)]
    public class GdlCommand : Command
    {
        public override string EnglishName => "GDL";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => RhinothequePlugIn.RunPython("gdl.py");
    }

    /// RhinothequeMiseAJour : vérifie tout de suite la dernière version des objets sur GitHub.
    [CommandStyle(Style.ScriptRunner)]
    public class MiseAJourCommand : Command
    {
        public override string EnglishName => "RhinothequeMiseAJour";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => RhinothequePlugIn.RunPython("gdl_maj.py");
    }
}
