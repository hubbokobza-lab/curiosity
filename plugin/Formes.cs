using System;
using System.Collections.Generic;
using Rhino.Geometry;

namespace Curiosity
{
    /// gdl_quads.paires et gdl_quads.reunir : mêmes choix, dans le même ordre, que la version Python (rhino/natif.py, tools/test_natif.py).
    public class Quads
    {
        public int Version => 1;

        double cos, sin;

        public void Regler(double cos_, double sin_) { cos = cos_; sin = sin_; }

        static bool Normale(double[] S, int p, int q, int r, double[] n)
        {
            p *= 3; q *= 3; r *= 3;
            double ux = S[q] - S[p], uy = S[q + 1] - S[p + 1], uz = S[q + 2] - S[p + 2], vx = S[r] - S[p], vy = S[r + 1] - S[p + 1], vz = S[r + 2] - S[p + 2];
            double x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, l = Math.Sqrt(x * x + y * y + z * z);
            if (!(l > 1e-14)) return false;
            n[0] = x / l; n[1] = y / l; n[2] = z / l;
            return true;
        }

        bool Convexe(double[] S, int[] P, double nx, double ny, double nz)
        {
            for (int i = 0; i < 4; i++)
            {
                int a = 3 * P[(i + 3) % 4], b = 3 * P[i], c = 3 * P[(i + 1) % 4];
                double ux = S[b] - S[a], uy = S[b + 1] - S[a + 1], uz = S[b + 2] - S[a + 2], vx = S[c] - S[b], vy = S[c + 1] - S[b + 1], vz = S[c + 2] - S[b + 2];
                double s = (uy * vz - uz * vy) * nx + (uz * vx - ux * vz) * ny + (ux * vy - uy * vx) * nz;
                if (s <= sin * Math.Sqrt((ux * ux + uy * uy + uz * uz) * (vx * vx + vy * vy + vz * vz))) return false;
            }
            return true;
        }

        /// S : x, y, z à la suite ; T : trois indices par triangle. Rend i, j, puis les quatre coins, à la suite.
        public int[] Paires(double[] S, int[] T)
        {
            int n = T.Length / 3;
            var normales = new double[n][];
            var ou = new Dictionary<long, int>(3 * n);
            var cles = new List<(int A, int B)>(3 * n);
            var vals = new List<(int I, int C)>(3 * n);
            for (int i = 0; i < n; i++)
            {
                var v = new double[3];
                if (!Normale(S, T[3 * i], T[3 * i + 1], T[3 * i + 2], v)) continue;
                normales[i] = v;
                for (int k = 0; k < 3; k++)
                {
                    int a = T[3 * i + k], b = T[3 * i + (k + 1) % 3];
                    long c = ((long)a << 32) | (uint)b;
                    if (ou.TryGetValue(c, out int q)) vals[q] = (i, T[3 * i + (k + 2) % 3]);
                    else { ou[c] = cles.Count; cles.Add((a, b)); vals.Add((i, T[3 * i + (k + 2) % 3])); }
                }
            }
            var voisins = new List<(int J, int[] Q)>[n];
            for (int i = 0; i < n; i++) voisins[i] = new List<(int, int[])>(3);
            void Mettre(int i, int j, int[] q)
            {
                int k = voisins[i].FindIndex(v => v.J == j);
                if (k < 0) voisins[i].Add((j, q)); else voisins[i][k] = (j, q);
            }
            for (int e = 0; e < cles.Count; e++)
            {
                var (a, b) = cles[e];
                var (i, c) = vals[e];
                if (!ou.TryGetValue(((long)b << 32) | (uint)a, out int r) || a > b) continue;
                var (j, d) = vals[r];
                if (j == i) continue;
                double[] u = normales[i], v = normales[j];
                if (d == c || u[0] * v[0] + u[1] * v[1] + u[2] * v[2] < cos) continue;
                double x = u[0] + v[0], y = u[1] + v[1], z = u[2] + v[2], l = Math.Sqrt(x * x + y * y + z * z);
                var q = new[] { a, d, b, c };
                if (!Convexe(S, q, x / l, y / l, z / l)) continue;
                Mettre(i, j, q); Mettre(j, i, q);
            }
            var pile = new List<int>();
            for (int i = 0; i < n; i++) if (voisins[i].Count > 0) pile.Add(i);
            pile.Sort((p, q) => voisins[p].Count != voisins[q].Count ? voisins[q].Count.CompareTo(voisins[p].Count) : q.CompareTo(p));
            var sortie = new List<int>();
            while (pile.Count > 0)
            {
                int i = pile[pile.Count - 1];
                pile.RemoveAt(pile.Count - 1);
                if (voisins[i].Count == 0) continue;
                var m = voisins[i][0];
                foreach (var v in voisins[i])
                {
                    int p = voisins[v.J].Count, q = voisins[m.J].Count;
                    if (p < q || p == q && v.J < m.J) m = v;
                }
                int j = m.J;
                sortie.Add(i); sortie.Add(j); sortie.AddRange(m.Q);
                foreach (int x in new[] { i, j })
                {
                    foreach (var v in voisins[x])
                    {
                        if (v.J == i || v.J == j) continue;
                        voisins[v.J].RemoveAll(w => w.J == x);
                        if (voisins[v.J].Count == 1) pile.Add(v.J);
                    }
                    voisins[x] = new List<(int, int[])>();
                }
            }
            return sortie.ToArray();
        }

        /// Le maillage, sur place. Les sommets sont lus en simple précision quand elle suffit, comme en Python.
        public void Reunir(Mesh m)
        {
            var f = m.Faces.ToIntArray(false);
            var tri = new List<int>();
            var T = new List<int>();
            for (int i = 0; i < f.Length; i += 4)
                if (f[i + 2] == f[i + 3]) { tri.Add(i / 4); T.Add(f[i]); T.Add(f[i + 1]); T.Add(f[i + 2]); }
            var s = m.Vertices.ToFloatArray();
            double loin = 0.0, taille = 0.0;
            for (int a = 0; a < 3; a++)
            {
                double x0 = double.MaxValue, x1 = double.MinValue;
                for (int i = a; i < s.Length; i += 3) { x0 = Math.Min(x0, s[i]); x1 = Math.Max(x1, s[i]); }
                loin = Math.Max(loin, Math.Max(Math.Abs(x0), Math.Abs(x1)));
                taille = Math.Max(taille, x1 - x0);
            }
            double[] S;
            if (loin < 1e3 * taille) S = Array.ConvertAll(s, q => (double)q);
            else
            {
                S = new double[s.Length];
                for (int i = 0; i < s.Length / 3; i++)
                {
                    var p = m.Vertices.Point3dAt(i);
                    S[3 * i] = p.X; S[3 * i + 1] = p.Y; S[3 * i + 2] = p.Z;
                }
            }
            var P = Paires(S, T.ToArray());
            if (P.Length == 0) return;
            var morts = new List<int>();
            for (int k = 0; k < P.Length; k += 6)
            {
                m.Faces.SetFace(tri[P[k]], P[k + 2], P[k + 3], P[k + 4], P[k + 5]);
                morts.Add(tri[P[k + 1]]);
            }
            m.Faces.DeleteFaces(morts);
            m.FaceNormals.ComputeFaceNormals();
        }

        /// Maillage neuf : sommets à la suite, quatre indices par face (le dernier répété pour un triangle).
        public Mesh Faire(double[] S, int[] F)
        {
            var m = new Mesh();
            for (int i = 0; i < S.Length; i += 3) m.Vertices.Add(S[i], S[i + 1], S[i + 2]);
            for (int i = 0; i < F.Length; i += 4)
                if (F[i + 2] == F[i + 3]) m.Faces.AddFace(F[i], F[i + 1], F[i + 2]); else m.Faces.AddFace(F[i], F[i + 1], F[i + 2], F[i + 3]);
            return m;
        }
    }

    /// rideau_tissu._traverses : plis où une ligne se croise elle-même.
    public class Plis
    {
        public int Version => 1;

        public int[] Traverses(double[] S, double[] D, int m)
        {
            int n = S.Length;
            double pas = Math.Max(1e-4, Math.Abs(S[n - 1] - S[0]) / n) * 3.0;
            var cases = new Dictionary<int, List<int>>();
            var sortie = new HashSet<int>();
            for (int i = 0; i < n - 1; i++)
            {
                double a = S[i], b = D[i], c = S[i + 1], d = D[i + 1];
                double x0 = Math.Min(a, c), x1 = Math.Max(a, c), y0 = Math.Min(b, d), y1 = Math.Max(b, d);
                for (int k = (int)Math.Floor(x0 / pas); k <= (int)Math.Floor(x1 / pas); k++)
                {
                    if (!cases.TryGetValue(k, out var L)) cases[k] = L = new List<int>();
                    foreach (int j in L)
                    {
                        if (j >= i - 1) continue;
                        double e = S[j], f = D[j], g = S[j + 1], h = D[j + 1];
                        if (Math.Max(e, g) < x0 || Math.Min(e, g) > x1 || Math.Max(f, h) < y0 || Math.Min(f, h) > y1) continue;
                        if (((c - a) * (f - b) - (d - b) * (e - a)) * ((c - a) * (h - b) - (d - b) * (g - a)) < 0.0
                            && ((g - e) * (b - f) - (h - f) * (a - e)) * ((g - e) * (d - f) - (h - f) * (c - e)) < 0.0)
                        {
                            sortie.Add(i / m); sortie.Add(j / m);
                        }
                    }
                    L.Add(i);
                }
            }
            var r = new int[sortie.Count];
            sortie.CopyTo(r);
            return r;
        }
    }

    /// tapis_plan.Appui (hauteur du sol sous un tapis) et la gêne des brins au bord d'un tapis posé par-dessus (tapis_plan.brins).
    public class Nappes
    {
        public int Version => 1;

        class Nappe { public double[] P, B; public double E, Rampe; public double[][] Trous; public Nappes Appui; public bool Franges; }
        readonly List<Nappe> L = new List<Nappe>();
        public double Marge { get; set; }

        /// p : contour ; b : sa boîte ; trous : contours à la suite, tailles : points de chacun.
        public void Ajouter(double[] p, double[] b, double e, double rampe, double[] trous, int[] tailles, Nappes appui, bool franges)
        {
            var T = new double[tailles.Length][];
            for (int i = 0, o = 0; i < T.Length; o += 2 * tailles[i], i++)
            {
                T[i] = new double[2 * tailles[i]];
                Array.Copy(trous, o, T[i], 0, T[i].Length);
            }
            L.Add(new Nappe { P = p, B = b, E = e, Rampe = rampe, Trous = T, Appui = appui, Franges = franges });
        }

        static bool Dedans(double[] P, double x, double y)
        {
            bool d = false;
            int j = P.Length - 2;
            for (int i = 0; i < P.Length; i += 2)
            {
                double yi = P[i + 1], yj = P[j + 1];
                if (yi > y != yj > y && x < (P[j] - P[i]) * (y - yi) / (yj - yi) + P[i]) d = !d;
                j = i;
            }
            return d;
        }

        static double Proche(double[] P, double x, double y, out double bx, out double by)
        {
            double best = 1e30, ax = P[P.Length - 2], ay = P[P.Length - 1];
            bx = by = 0.0;
            for (int i = 0; i < P.Length; i += 2)
            {
                double cx = P[i], cy = P[i + 1], ux = cx - ax, uy = cy - ay, l = ux * ux + uy * uy;
                double t = l < 1e-18 ? 0.0 : ((x - ax) * ux + (y - ay) * uy) / l;
                t = t < 0.0 ? 0.0 : t > 1.0 ? 1.0 : t;
                double qx = ax + t * ux, qy = ay + t * uy, d = (x - qx) * (x - qx) + (y - qy) * (y - qy);
                if (d < best) { best = d; bx = qx; by = qy; }
                ax = cx; ay = cy;
            }
            return Math.Sqrt(best);
        }

        static double[] Trou(Nappe p, double x, double y)
        {
            foreach (var H in p.Trous) if (Dedans(H, x, y)) return H;
            return null;
        }

        public double Hauteur(double x, double y, double jeu)
        {
            double h = 0.0;
            foreach (var p in L)
            {
                double porte = Marge + p.Rampe * 0.12, t;
                if (x < p.B[0] - porte || x > p.B[2] + porte || y < p.B[1] - porte || y > p.B[3] + porte) continue;
                var trou = Trou(p, x, y);
                if (trou == null && Dedans(p.P, x, y)) t = (p.Appui != null ? p.Appui.Hauteur(x, y, jeu) : 0.0) + p.E + jeu;
                else
                {
                    double d = Proche(trou ?? p.P, x, y, out double qx, out double qy);
                    t = (p.Appui != null ? p.Appui.Hauteur(qx, qy, jeu) : 0.0) + p.E + jeu;
                    double u = (d - Marge) / Math.Max(0.03, p.Rampe * t);
                    t = u >= 1.0 ? 0.0 : u <= 0.0 ? t : t * 0.5 * (1.0 + Math.Cos(Math.PI * u));
                }
                if (t <= 0.0) continue;
                double k = 0.004, m = h > 0.0 ? Math.Max(0.0, k - Math.Abs(h - t)) : 0.0;
                h = Math.Max(h, t) + m * m / (4.0 * k);
            }
            return h;
        }

        /// Part de sa hauteur que garde un brin planté là ; 0 : il n'y pousse pas.
        public double Gene(double x, double y, double portee, double marge, double lean, double bas)
        {
            double k = 1.0;
            foreach (var p in L)
            {
                if (x < p.B[0] - portee || x > p.B[2] + portee || y < p.B[1] - portee || y > p.B[3] + portee) continue;
                var vide = Trou(p, x, y);
                double d = Proche(vide ?? p.P, x, y, out _, out _);
                if (vide == null && Dedans(p.P, x, y))
                {
                    if (!p.Franges && d > 0.008) return 0.0;
                    d = 0.0;
                }
                k = Math.Min(k, Math.Max(bas, (d - marge) / lean));
            }
            return k;
        }
    }

    /// Le sol et le mur d'un rideau qui n'est pas droit (rideau_tissu._poser_au_sol.obstacle).
    public class MurTissu
    {
        public int Version => 1;

        double[] P, S, T, sol;
        double fond;
        public double Monte { get; set; }

        public void Regler(double[] p, double[] s, double[] t, double[] sol_, double fond_) { P = p; S = s; T = t; sol = sol_; fond = fond_; suite = new int[0]; Boites(); }

        // Les segments par paquets de PAQUET, avec leur boîte : un paquet plus loin que le segment de la dernière fois ne peut pas être le
        // plus proche. La marge couvre les arrondis : seuls des segments perdants sont sautés, la réponse ne change pas.
        const int PAQUET = 8;
        double[] boites, abscisse = new double[0];
        int[] suite = new int[0];

        void Boites()
        {
            int n = (S.Length - 1 + PAQUET - 1) / PAQUET;
            boites = new double[4 * n];
            for (int p = 0; p < n; p++)
            {
                double x0 = double.MaxValue, y0 = double.MaxValue, x1 = double.MinValue, y1 = double.MinValue;
                for (int i = p * PAQUET; i <= Math.Min(S.Length - 1, (p + 1) * PAQUET); i++)
                {
                    x0 = Math.Min(x0, P[2 * i]); x1 = Math.Max(x1, P[2 * i]);
                    y0 = Math.Min(y0, P[2 * i + 1]); y1 = Math.Max(y1, P[2 * i + 1]);
                }
                boites[4 * p] = x0; boites[4 * p + 1] = y0; boites[4 * p + 2] = x1; boites[4 * p + 3] = y1;
            }
        }

        double Ecart(int i, double x, double y, out double s)
        {
            double ax = P[2 * i], ay = P[2 * i + 1], u = P[2 * i + 2] - ax, v = P[2 * i + 3] - ay, l = S[i + 1] - S[i];
            double q = Math.Min(1.0, Math.Max(0.0, ((x - ax) * u + (y - ay) * v) / (l * l)));
            double ex = x - ax - q * u, ey = y - ay - q * v;
            s = S[i] + q * l;
            return ex * ex + ey * ey;
        }

        /// rideau_tissu.Ligne.projeter, pour tous les points du tissu à la fois.
        internal void Chercher(double[] X, double[] Y)
        {
            int n = X.Length, lots = Math.Max(1, Math.Min(Environment.ProcessorCount, n / 400));
            if (suite.Length != n) { suite = new int[n]; abscisse = new double[n]; }
            void Lot(int k)
            {
                for (int i = (int)((long)n * k / lots); i < (int)((long)n * (k + 1) / lots); i++)
                {
                    double x = X[i], y = Y[i], borne = Ecart(suite[i], x, y, out _) * (1.0 + 1e-9) + 1e-15, mieux = double.MaxValue;
                    for (int p = 0; 4 * p < boites.Length; p++)
                    {
                        double dx = Math.Max(0.0, Math.Max(boites[4 * p] - x, x - boites[4 * p + 2])), dy = Math.Max(0.0, Math.Max(boites[4 * p + 1] - y, y - boites[4 * p + 3]));
                        if (dx * dx + dy * dy > borne) continue;
                        for (int j = p * PAQUET; j < Math.Min(S.Length - 1, (p + 1) * PAQUET); j++)
                        {
                            double e = Ecart(j, x, y, out double s);
                            if (e < mieux) { mieux = e; abscisse[i] = s; suite[i] = j; }
                        }
                    }
                }
            }
            if (lots > 1) System.Threading.Tasks.Parallel.For(0, lots, Lot); else Lot(0);
        }

        double AuSol(double s)
        {
            if (s <= sol[0]) return sol[1];
            for (int i = 2; i < sol.Length; i += 2)
                if (s <= sol[i])
                {
                    double l = sol[i] - sol[i - 2];
                    return sol[i - 1] + (sol[i + 1] - sol[i - 1]) * (s - sol[i - 2]) / (l == 0.0 ? 1.0 : l);
                }
            return sol[sol.Length - 1];
        }

        void Placer(double s, double d, out double x, out double y)
        {
            int n = S.Length, i = 0;
            while (i < n && S[i] <= s) i++;
            i = Math.Min(Math.Max(i - 1, 0), n - 2);
            double q = (s - S[i]) / (S[i + 1] - S[i]), r = q < 0.0 ? 0.0 : q > 1.0 ? 1.0 : q;
            double tx = T[2 * i] + (T[2 * i + 2] - T[2 * i]) * r, ty = T[2 * i + 1] + (T[2 * i + 3] - T[2 * i + 1]) * r;
            double k = Math.Sqrt(tx * tx + ty * ty);
            if (k == 0.0) k = 1.0;
            x = P[2 * i] + (P[2 * i + 2] - P[2 * i]) * q + d * ty / k;
            y = P[2 * i + 1] + (P[2 * i + 3] - P[2 * i + 1]) * q - d * tx / k;
        }

        internal void Repondre(MoteurTissu t, int k, double x, double y, double z)
        {
            double s = abscisse[k];
            Placer(s, 0.0, out double px, out double py);
            Placer(s, 1.0, out double bx, out double by);
            double nx = bx - px, ny = by - py;
            t.Ajouter(k, x, y, AuSol(s) - Monte, 0.0, 0.0, 1.0);
            t.Ajouter(k, px + nx * fond, py + ny * fond, z, nx, ny, 0.0);
        }
    }
}
