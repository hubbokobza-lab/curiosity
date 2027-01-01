using System;
using Rhino;
using Rhino.DocObjects;

namespace Curiosity
{
    /// Fichier rouvert : le trou suit sa fenêtre grâce à une veille en Python (rhino/gdl_menuiserie.py), qui ne tourne que si un outil
    /// Curiosity a servi. Ici, le premier mouvement d'une fenêtre ou d'un mur percé la lance, une fois par session de Rhino.
    /// Rien n'est lu ni lancé avant ce mouvement.
    static class VeilleFenetres
    {
        static bool Lancee;

        public static void Brancher()
        {
            RhinoDoc.ReplaceRhinoObject += Remplace;
            RhinoDoc.AddRhinoObject += Change;
            RhinoDoc.DeleteRhinoObject += Change;
        }

        static void Remplace(object sender, RhinoReplaceObjectEventArgs e) => Voir(e.NewRhinoObject, e.Document);
        static void Change(object sender, RhinoObjectEventArgs e) => Voir(e.TheObject, e.TheObject?.Document);

        static void Voir(RhinoObject o, RhinoDoc doc)
        {
            if (Lancee || o == null || doc == null || doc.IsOpening || doc.IsHeadless) return;
            if (o.ObjectType == ObjectType.InstanceReference)
            {
                var id = o.Attributes.GetUserString("GDL_ID");
                if (id != "FENETRE" && id != "FENETRE-COURBE" && id != "PORTE") return;
            }
            else if (o.ObjectType != ObjectType.Brep && o.ObjectType != ObjectType.Extrusion || string.IsNullOrEmpty(o.Attributes.GetUserString("Curiosity Mur"))) return;
            Lancee = true;
            System.Environment.SetEnvironmentVariable("CURIOSITY_FENETRE", doc.RuntimeSerialNumber + ";" + doc.CurrentUndoRecordSerialNumber);
            RhinoApp.Idle += Lancer;
        }

        static void Lancer(object sender, EventArgs e)
        {
            if (Rhino.Commands.Command.InCommand()) return;
            RhinoApp.Idle -= Lancer;
            var doc = RhinoDoc.ActiveDoc;
            if (doc == null) return;
            var avant = doc.UndoRecordingEnabled;
            doc.UndoRecordingEnabled = false;      // le script n'écrit rien : pas de pas d'annulation entre le mouvement et le trou
            try { CuriosityPlugIn.RunPython("fenetre_veille.py"); }
            finally { doc.UndoRecordingEnabled = avant; }
        }
    }
}
