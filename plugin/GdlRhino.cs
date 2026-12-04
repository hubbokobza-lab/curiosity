using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using Rhino;
using Rhino.Commands;
using Rhino.PlugIns;

[assembly: Guid("6E0F4C1A-3B8D-4E57-9C42-7A1D2B5F9E31")]
[assembly: PlugInDescription(DescriptionType.Organization, "Bouchaud Architectes")]
[assembly: PlugInDescription(DescriptionType.WebSite, "https://github.com/hubbokobza-lab/gdl-rhino")]
[assembly: PlugInDescription(DescriptionType.Email, "manon@boiteapart.com")]

namespace GdlRhino
{
    public class GdlRhinoPlugIn : PlugIn
    {
        public static GdlRhinoPlugIn Instance { get; private set; }
        public GdlRhinoPlugIn() { Instance = this; }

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
                RhinoApp.WriteLine("GDL-Rhino : script introuvable ({0}). Réinstaller le paquet.", path);
                return Result.Failure;
            }
            return RhinoApp.RunScript("_-RunPythonScript \"" + path + "\"", false) ? Result.Success : Result.Failure;
        }
    }

    /// GDL : sans sélection, ouvre le catalogue d'objets ; avec un objet GDL sélectionné, ses options.
    [CommandStyle(Style.ScriptRunner)]
    public class GdlCommand : Command
    {
        public override string EnglishName => "GDL";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => GdlRhinoPlugIn.RunPython("gdl.py");
    }

    /// GDLMiseAJour : vérifie tout de suite la dernière version des objets sur GitHub.
    [CommandStyle(Style.ScriptRunner)]
    public class GdlMiseAJourCommand : Command
    {
        public override string EnglishName => "GDLMiseAJour";
        protected override Result RunCommand(RhinoDoc doc, RunMode mode) => GdlRhinoPlugIn.RunPython("gdl_maj.py");
    }
}
