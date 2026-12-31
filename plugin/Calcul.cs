using System;
using System.Collections.Generic;
using Rhino.Geometry;

namespace Curiosity
{
    /// Boucles de calcul trop lentes en Python. Chaque méthode refait, opération par opération, une fonction Python qui reste en
    /// secours (rhino/natif.py) : mêmes nombres des deux côtés, contrôlé par tools/test_natif.py. Version : à changer des deux côtés
    /// quand une méthode change de sens ou de paramètres ; un code Python qui en attend une autre se passe de ce fichier.
    public class Calcul
    {
        public int Version => 1;

        struct Case { public double Cle, X, Z, A, B; public int[] Segs; }

        /// ferronnerie_plan.plus_grand_vide. segs : ax, az, bx, bz, demi-épaisseur, à la suite. Rend {diamètre, x, z}.
        public double[] PlusGrandVide(double[] segs, double longueur, double z0, double z1, double pente, double precision)
        {
            int n = segs.Length / 5;
            int nx = Math.Max(1, (int)Math.Ceiling(longueur / 0.06)), nz = Math.Max(1, (int)Math.Ceiling((z1 - z0) / 0.06));
            double lx = longueur / nx / 2.0, lz = (z1 - z0) / nz / 2.0;
            double r = 0.0, rx = 0.0, rz = 0.0;
            var tas = new List<Case>();
            var tous = new int[n];
            for (int i = 0; i < n; i++) tous[i] = i;
            var D = new double[n];

            void Voir(double x, double z, double a, double b, int[] s)
            {
                double y = z + pente * x, d = double.PositiveInfinity;
                for (int q = 0; q < s.Length; q++)
                {
                    int o = 5 * s[q];
                    double ax = segs[o], az = segs[o + 1], ux = segs[o + 2] - ax, uz = segs[o + 3] - az;
                    double l = ux * ux + uz * uz;
                    double k = l < 1e-18 ? 0.0 : ((x - ax) * ux + (y - az) * uz) / l;
                    k = k < 0 ? 0.0 : k > 1 ? 1.0 : k;
                    double dx = x - ax - k * ux, dz = y - az - k * uz;
                    double e = Math.Sqrt(dx * dx + dz * dz) - segs[o + 4];
                    D[q] = e;
                    if (e < d) d = e;
                }
                if (d > r) { r = d; rx = x; rz = z; }
                double h = b + Math.Abs(pente) * a, diag = Math.Sqrt(a * a + h * h);
                if (d + diag <= r + precision) return;
                var garde = new List<int>();
                for (int q = 0; q < s.Length; q++) if (D[q] <= d + 2 * diag) garde.Add(s[q]);
                Pousser(tas, new Case { Cle = -d - diag, X = x, Z = z, A = a, B = b, Segs = garde.ToArray() });
            }
            for (int i = 0; i < nx; i++)
                for (int j = 0; j < nz; j++)
                    Voir((2 * i + 1) * lx, z0 + (2 * j + 1) * lz, lx, lz, tous);
            while (tas.Count > 0 && -tas[0].Cle > r + precision)
            {
                var c = Tirer(tas);
                foreach (var sx in new[] { -0.5, 0.5 })
                    foreach (var sz in new[] { -0.5, 0.5 })
                        Voir(c.X + sx * c.A, c.Z + sz * c.B, c.A / 2.0, c.B / 2.0, c.Segs);
            }
            return new[] { 2 * r, rx, rz };
        }

        static bool Avant(in Case a, in Case b)      // l'ordre des tuples de Python
        {
            if (a.Cle != b.Cle) return a.Cle < b.Cle;
            if (a.X != b.X) return a.X < b.X;
            if (a.Z != b.Z) return a.Z < b.Z;
            return a.A != b.A ? a.A < b.A : a.B < b.B;
        }

        static void Pousser(List<Case> t, Case c)
        {
            t.Add(c);
            int i = t.Count - 1;
            while (i > 0 && Avant(c, t[(i - 1) / 2])) { t[i] = t[(i - 1) / 2]; i = (i - 1) / 2; }
            t[i] = c;
        }

        static Case Tirer(List<Case> t)
        {
            var tete = t[0];
            var c = t[t.Count - 1];
            t.RemoveAt(t.Count - 1);
            int n = t.Count, i = 0;
            if (n == 0) return tete;
            while (2 * i + 1 < n)
            {
                int j = 2 * i + 1;
                if (j + 1 < n && Avant(t[j + 1], t[j])) j++;
                if (!Avant(t[j], c)) break;
                t[i] = t[j];
                i = j;
            }
            t[i] = c;
            return tete;
        }

        /// gdl_ferronnerie.cintrer, pour un maillage : chaque sommet est porté sur la surface « cible », dressée à la verticale d'une courbe.
        /// Sur une verticale, seul z change : la surface n'est lue qu'une fois par abscisse.
        public Mesh Cintrer(Mesh droit, Surface cible, double longueur)
        {
            var m = droit.DuplicateMesh();
            var P = m.Vertices.ToPoint3dArray();
            var lus = new Dictionary<double, double[]>();
            for (int i = 0; i < P.Length; i++)
            {
                double x = Math.Min(longueur, Math.Max(0.0, P[i].X));
                if (!lus.TryGetValue(x, out var q))
                {
                    cible.Evaluate(x, 0.0, 1, out var p, out var d);
                    double l = Math.Sqrt(d[0].X * d[0].X + d[0].Y * d[0].Y);
                    if (l == 0.0) l = 1.0;
                    lus[x] = q = new[] { p.X, p.Y, p.Z, d[0].X / l, d[0].Y / l };
                }
                m.Vertices.SetVertex(i, new Point3d(q[0] - P[i].Y * q[4], q[1] + P[i].Y * q[3], q[2] + P[i].Z));
            }
            m.Normals.ComputeNormals();
            m.Compact();
            return m;
        }
    }
}
