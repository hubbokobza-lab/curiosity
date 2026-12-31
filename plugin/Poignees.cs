using System;
using System.Collections.Generic;
using System.Globalization;
using Rhino;
using Rhino.Commands;
using Rhino.DocObjects;
using Rhino.DocObjects.Custom;
using Rhino.Geometry;

namespace Curiosity
{
    /// Poignées d'un objet Curiosity posé : les HOTSPOT éditables de son script GDL, montrés comme des
    /// points de contrôle Rhino. Les positions (mètres, repère local de l'objet) sont calculées par le
    /// Python (rhino/gdl_poignees.py) et rangées dans le texte utilisateur GDL_POIGNEES de l'objet.
    /// À la fin d'un glissement, le Python reçoit la nouvelle position, change le paramètre et reconstruit.
    public class CuriosityGrips : CustomObjectGrips
    {
        public const string UserPrises = "GDL_POIGNEES";
        public const string Variable = "CURIOSITY_POIGNEE";
        Guid _owner;
        Transform _xf, _inv;

        public static Point3d[] Lire(RhinoObject obj)
        {
            var txt = obj?.Attributes.GetUserString(UserPrises);
            var pts = new List<Point3d>();
            if (string.IsNullOrEmpty(txt)) return pts.ToArray();
            foreach (var p in txt.Split(';'))
            {
                var c = p.Split(',');
                if (c.Length != 3) continue;
                pts.Add(new Point3d(double.Parse(c[0], CultureInfo.InvariantCulture),
                                    double.Parse(c[1], CultureInfo.InvariantCulture),
                                    double.Parse(c[2], CultureInfo.InvariantCulture)));
            }
            return pts.ToArray();
        }

        /// Repère local GDL (mètres) -> monde : position de l'instance, puis unité du document.
        static Transform Repere(InstanceObject io)
        {
            var k = RhinoMath.UnitScale(UnitSystem.Meters, io.Document.ModelUnitSystem);
            return io.InstanceXform * Transform.Scale(Point3d.Origin, k);
        }

        public bool Creer(InstanceObject io)
        {
            var pts = Lire(io);
            if (pts.Length == 0) return false;
            _owner = io.Id;
            _xf = Repere(io);
            _xf.TryGetInverse(out _inv);
            foreach (var p in pts)
            {
                var g = new CustomGripObject();
                g.OriginalLocation = _xf * p;
                AddGrip(g);
            }
            return true;
        }


        protected override void OnDraw(GripsDrawEventArgs args)
        {
            // pendant le glissement : un trait de l'ancienne à la nouvelle position
            if (GripsMoved)
            {
                for (int i = 0; i < GripCount; i++)
                {
                    var g = Grip(i);
                    if (g.Moved) args.Display.DrawDottedLine(g.OriginalLocation, g.CurrentLocation, args.GripColor);
                }
            }
            base.OnDraw(args);
        }

        /// Fin du glissement : on ne rend pas de géométrie (l'objet reste un bloc) ; la reconstruction
        /// se fait par le Python, dès que Rhino est libre.
        protected override GeometryBase NewGeometry()
        {
            var parts = new List<string> { _owner.ToString() };
            for (int i = 0; i < GripCount; i++)
            {
                var g = Grip(i);
                if (!g.Moved) continue;
                var p = _inv * g.CurrentLocation;
                parts.Add(string.Format(CultureInfo.InvariantCulture, "{0}:{1:R},{2:R},{3:R}", i, p.X, p.Y, p.Z));
            }
            if (parts.Count > 1)
            {
                System.Environment.SetEnvironmentVariable(Variable, string.Join("|", parts));
                Planifier();
            }
            return null;
        }

        static bool _prevu;
        static void Planifier()
        {
            if (_prevu) return;
            _prevu = true;
            RhinoApp.Idle += AuRepos;
        }

        static void AuRepos(object sender, EventArgs e)
        {
            RhinoApp.Idle -= AuRepos;
            _prevu = false;
            var doc = RhinoDoc.ActiveDoc;
            CuriosityPlugIn.RunPython("gdl_poignees_maj.py");
            if (doc != null) Activer(doc, doc.Objects.GetSelectedObjects(false, false));
            doc?.Views.Redraw();
        }

        /// Montre les poignées des objets Curiosity donnés (ceux qui ont des prises calculées).
        public static int Activer(RhinoDoc doc, IEnumerable<RhinoObject> objs)
        {
            int n = 0;
            foreach (var o in objs)
            {
                if (!(o is InstanceObject io) || Lire(io).Length == 0) continue;
                if (io.GripsOn) io.GripsOn = false;
                var grips = new CuriosityGrips();
                if (grips.Creer(io) && io.EnableCustomGrips(grips)) n++;
            }
            return n;
        }

        /// Rhino rappelle ceci pour rallumer les poignées (annulation, PointsOn…).
        public static void Enabler(RhinoObject obj)
        {
            if (obj is InstanceObject io && Lire(io).Length > 0)
            {
                var grips = new CuriosityGrips();
                if (grips.Creer(io)) io.EnableCustomGrips(grips);
            }
        }
    }

    /// CuriosityPoignees : montre les poignées (HOTSPOT éditables) des objets Curiosity sélectionnés.
    [CommandStyle(Style.ScriptRunner)]
    public class PoigneesCommand : Command
    {
        public override string EnglishName => "CuriosityPoignees";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            var sel = new List<RhinoObject>(doc.Objects.GetSelectedObjects(false, false));
            if (sel.Count == 0)
            {
                var r = Rhino.Input.RhinoGet.GetMultipleObjects("Objets Curiosity à régler", false, ObjectType.InstanceReference, out var refs);
                if (r != Result.Success) return r;
                foreach (var oref in refs) { oref.Object().Select(true); }
            }
            CuriosityPlugIn.RunPython("gdl_poignees_on.py");
            int n = CuriosityGrips.Activer(doc, doc.Objects.GetSelectedObjects(false, false));
            if (n > 0)
                RhinoApp.WriteLine("Curiosity : poignées affichées sur {0} objet(s). Tirer une poignée change le paramètre ; Échap annule le glissement.", n);
            else
                RhinoApp.WriteLine("Curiosity : aucune poignée utilisable sur la sélection (voir les messages ci-dessus).");
            doc.Views.Redraw();
            return n > 0 ? Result.Success : Result.Nothing;
        }
    }
}
