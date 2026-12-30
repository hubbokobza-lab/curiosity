// Exécute un script IronPython (le moteur de Rhino 7) avec le vrai RhinoCommon, sans ouvrir Rhino : voir tools/hors_rhino.py.
using System.Runtime.InteropServices;
using System.Runtime.Loader;

static class Programme
{
    static readonly string Rhino = Environment.GetEnvironmentVariable("CURIOSITY_RHINO_DLL")!;
    static readonly string Natif = Environment.GetEnvironmentVariable("CURIOSITY_RHINO_NATIF")!;

    static int Main(string[] args)
    {
        AssemblyLoadContext.Default.Resolving += (c, n) =>
        {
            foreach (var d in new[] { Rhino, Environment.GetEnvironmentVariable("CURIOSITY_SDK") ?? "" })
            {
                var f = Path.Combine(d, n.Name + ".dll");
                if (File.Exists(f)) return c.LoadFromAssemblyPath(f);
            }
            return null;
        };
        AssemblyLoadContext.Default.ResolvingUnmanagedDll += (a, n) => n == "rhcommon_c" ? NativeLibrary.Load(Natif) : IntPtr.Zero;
        return Lancer(args);
    }

    static int Lancer(string[] args)
    {
        var moteur = IronPython.Hosting.Python.CreateEngine();
        moteur.Runtime.LoadAssembly(AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(Rhino, "RhinoCommon.dll")));
        moteur.Runtime.LoadAssembly(typeof(System.Drawing.Color).Assembly);
        var chemins = moteur.GetSearchPaths();
        chemins.Add(Path.Combine(Rhino, "Lib"));
        foreach (var v in new[] { "CURIOSITY_PYLIB", "CURIOSITY_RS" })
            if (Environment.GetEnvironmentVariable(v) is { Length: > 0 } d) chemins.Add(d);
        moteur.SetSearchPaths(chemins);
        var argv = new IronPython.Runtime.List();
        foreach (var a in args) argv.Add(a);
        IronPython.Hosting.Python.GetSysModule(moteur).SetVariable("argv", argv);
        try
        {
            var portee = moteur.CreateScope();
            portee.SetVariable("__name__", "__main__");
            portee.SetVariable("__file__", args[0]);
            moteur.CreateScriptSourceFromFile(args[0], System.Text.Encoding.UTF8, Microsoft.Scripting.SourceCodeKind.File).Execute(portee);
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(moteur.GetService<Microsoft.Scripting.Hosting.ExceptionOperations>().FormatException(e));
            return 1;
        }
        return 0;
    }
}
