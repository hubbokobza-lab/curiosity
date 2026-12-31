using System;
using System.Collections.Generic;
using System.Diagnostics;

namespace Curiosity
{
    /// Les boucles de rhino/tissu.py, opération par opération : même entrée, mêmes nombres au dernier chiffre (tools/test_natif.py).
    /// Python prépare tout (liens, masses, obstacles) et lit le résultat ; il refait le calcul seul quand ce fichier manque. Ne rien
    /// réordonner ni factoriser ici : l'arrondi changerait, donc la forme.
    public class MoteurTissu
    {
        public int Version => 1;

        class Liens { public int[] I, J; public double[] Q, A, B; public int Sens; }

        double[] X, Y, Z, PX, PY, PZ, w, tenusP, railsP;
        int[] faces = new int[0], tenus = new int[0], rails = new int[0];
        readonly List<Liens> groupes = new List<Liens>();
        double epaisseur, frottement, amorti, pas, gx, gy, gz, vitesseMax, pression, volumeVise, fermete, contactSoi, seuil, maille, poids;
        int cadence = 4, iterations = 1;
        bool neuf = true, contact, plansDonnes;
        HashSet<long> proches = new HashSet<long>();
        Liens paires = Vide();
        readonly List<object> obstacles = new List<object>();
        int nPlans;
        int[] planI = new int[256];
        double[] planN = new double[1024];

        public int Fait { get; set; }
        public int Calme { get; set; }
        public double Vitesse { get; set; }
        public double Volume { get; set; }

        static Liens Vide() => new Liens { I = new int[0], J = new int[0], Q = new double[0], A = new double[0], B = new double[0], Sens = -1 };

        // ------------------------------------------------------------ ce que Python donne
        public void Placer(double[] x, double[] y, double[] z, double[] px, double[] py, double[] pz)
        { X = x; Y = y; Z = z; PX = px; PY = py; PZ = pz; }

        public double[] Lire(int k) => new[] { X, Y, Z, PX, PY, PZ }[k];

        /// Élan supprimé, obstacle oublié.
        public void Oublier() { nPlans = 0; paires = Vide(); neuf = true; }

        public void Preparer(double[] w_, int[] faces_, double maille_, double poids_)
        { w = w_; faces = faces_; maille = maille_; poids = poids_; groupes.Clear(); }

        public void Lier(int[] i, int[] j, double[] q, double[] a, double[] b, int sens)
        { groupes.Add(new Liens { I = i, J = j, Q = q, A = a, B = b, Sens = sens }); }

        public void Tenir(int[] i, double[] p, int[] r, double[] ab) { tenus = i; tenusP = p; rails = r; railsP = ab; }

        public void Eloigner(int[] a, int[] b)
        {
            proches = new HashSet<long>();
            for (int k = 0; k < a.Length; k++) proches.Add(((long)a[k] << 32) | (uint)b[k]);
        }

        public void Regler(double[] v)
        {
            epaisseur = v[0]; frottement = v[1]; amorti = v[2]; pas = v[3]; gx = v[4]; gy = v[5]; gz = v[6]; vitesseMax = v[7]; pression = v[8];
            volumeVise = v[9]; fermete = v[10]; cadence = (int)v[11]; iterations = (int)v[12]; contactSoi = v[13]; seuil = v[14];
        }

        /// contact : il y a un obstacle ; ici : il est décrit par les appels qui suivent, sinon Python donne les plans (DonnerPlans).
        public void Contact(bool contact_, bool ici) { contact = contact_; plansDonnes = contact_ && !ici; obstacles.Clear(); }

        public void Obstacle(object o) { obstacles.Add(o); }

        public void Plan(double px, double py, double pz, double nx, double ny, double nz) { obstacles.Add(new[] { px, py, pz, nx, ny, nz }); }

        /// Vrai quand un pas est resté en suspens : Python doit dire où est l'obstacle (DonnerPlans), puis rappeler Avancer.
        public bool AttendPlans { get; private set; }
        bool enSuspens;

        public void DonnerPlans(int[] i, double[] n)
        {
            nPlans = i.Length;
            planI = i;
            planN = n;
            AttendPlans = false;
        }

        // ------------------------------------------------------------ calcul
        /// Au plus « n » pas et environ « ms » millisecondes ; s'arrête au repos si « repos », ou quand Python doit donner des plans.
        public int Avancer(int n, double ms, bool repos)
        {
            var t = Stopwatch.StartNew();
            int k = 0;
            while (k < n && !AttendPlans && (enSuspens || !(repos && Calme >= 20)))
            {
                if (!enSuspens) Debut();
                if (AttendPlans) { enSuspens = true; break; }
                enSuspens = false;
                Fin();
                k++;
                if (t.Elapsed.TotalMilliseconds > ms) break;
            }
            return k;
        }

        void Debut()
        {
            Elan();
            if (pression != 0.0 && faces.Length > 0) Gonfler();
            for (int q = 0; q < iterations; q++)
                foreach (var g in groupes) Longueurs(g);
            if (contactSoi != 0.0)
            {
                if (Fait % cadence == 0 || neuf) Voisins();
                Longueurs(paires);
            }
            if (!contact || !(Fait % cadence == 0 || neuf)) return;
            if (plansDonnes) AttendPlans = true;
            else Interroger();
        }

        void Fin()
        {
            if (contact) Appuyer();
            neuf = false;
            for (int k = 0; k < tenus.Length; k++)
            {
                int i = tenus[k];
                X[i] = tenusP[3 * k]; Y[i] = tenusP[3 * k + 1]; Z[i] = tenusP[3 * k + 2];
            }
            for (int k = 0; k < rails.Length; k++)
            {
                int i = rails[k], o = 6 * k;
                double ax = railsP[o], ay = railsP[o + 1], az = railsP[o + 2], dx = railsP[o + 3] - ax, dy = railsP[o + 4] - ay, dz = railsP[o + 5] - az;
                double q = dx * dx + dy * dy + dz * dz;
                double s = q != 0.0 ? Math.Max(0.0, Math.Min(1.0, ((X[i] - ax) * dx + (Y[i] - ay) * dy + (Z[i] - az) * dz) / q)) : 0.0;
                X[i] = ax + dx * s; Y[i] = ay + dy * s; Z[i] = az + dz * s;
            }
            Fait++;
            Calme = Vitesse < seuil ? Calme + 1 : 0;
        }

        void Elan()
        {
            double h = pas, ax = gx * h * h, ay = gy * h * h, az = gz * h * h;
            double garde = 1.0 - amorti, limite = (vitesseMax * h) * (vitesseMax * h), vmax = 0.0;
            for (int i = 0; i < X.Length; i++)
            {
                double x = X[i], y = Y[i], z = Z[i], vx = x - PX[i], vy = y - PY[i], vz = z - PZ[i];
                double v = vx * vx + vy * vy + vz * vz;
                if (v > vmax) vmax = v;
                v = v > limite ? garde * Math.Sqrt(limite / v) : garde;
                vx *= v; vy *= v; vz *= v;
                PX[i] = x; PY[i] = y; PZ[i] = z;
                X[i] = x + vx + ax; Y[i] = y + vy + ay; Z[i] = z + vz + az;
            }
            Vitesse = Fait != 0 ? Math.Sqrt(vmax) / h : vitesseMax;
        }

        double[] normales = new double[0];

        void Gonfler()
        {
            int n = faces.Length / 3;
            if (normales.Length != 3 * n) normales = new double[3 * n];
            double ox = X[0], oy = Y[0], oz = Z[0], v = 0.0;
            for (int f = 0; f < 3 * n; f += 3)
            {
                int a = faces[f], b = faces[f + 1], c = faces[f + 2];
                double ax = X[a], ay = Y[a], az = Z[a];
                double ux = X[b] - ax, uy = Y[b] - ay, uz = Z[b] - az, vx = X[c] - ax, vy = Y[c] - ay, vz = Z[c] - az;
                double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
                normales[f] = nx; normales[f + 1] = ny; normales[f + 2] = nz;
                v += (ax - ox) * nx + (ay - oy) * ny + (az - oz) * nz;
            }
            Volume = v / 6.0;
            double p = pression;
            if (volumeVise != 0.0)
                p *= Math.Max(-0.5, Math.Min(4.0, fermete * 10.0 * (volumeVise / Math.Max(Volume, volumeVise * 0.05) - 1.0)));
            double m = p * pas * pas / poids;
            if (Math.Abs(m) > 0.1 * maille) p *= 0.1 * maille / Math.Abs(m);
            double k = p * pas * pas / 6.0;
            for (int f = 0; f < 3 * n; f += 3)
            {
                double nx = normales[f] * k, ny = normales[f + 1] * k, nz = normales[f + 2] * k;
                for (int s = 0; s < 3; s++)
                {
                    int i = faces[f + s];
                    double q = w[i];
                    X[i] += nx * q; Y[i] += ny * q; Z[i] += nz * q;
                }
            }
        }

        void Longueurs(Liens g)
        {
            double[] x = X, y = Y, z = Z, Q = g.Q, A = g.A, B = g.B;
            int[] I = g.I, J = g.J;
            int sens = g.Sens;
            for (int k = 0; k < I.Length; k++)
            {
                int i = I[k], j = J[k];
                double q = Q[k], dx = x[j] - x[i], dy = y[j] - y[i], dz = z[j] - z[i];
                double s = dx * dx + dy * dy + dz * dz;
                if (sens > 0 ? !(s > q) : sens < 0 && !(s < q)) continue;
                s = q / (s + q) - 0.5;
                dx *= s; dy *= s; dz *= s;
                double a = A[k], b = B[k];
                x[i] -= dx * a; y[i] -= dy * a; z[i] -= dz * a;
                x[j] += dx * b; y[j] += dy * b; z[j] += dz * b;
            }
        }

        /// Les couples (j, i), j avant i, dans l'ordre de la version Python : case par case, puis par numéro. Chaque point se cherche
        /// seul ; les morceaux sont faits en même temps puis mis bout à bout, l'ordre ne change donc pas.
        void Voisins()
        {
            double e = contactSoi, c = 1.0 / (1.5 * e);
            int n = X.Length, lots = Math.Max(1, Math.Min(Environment.ProcessorCount, n / 400));
            var cases = new Dictionary<(int, int, int), List<int>>(n);
            var ou = new (int A, int B, int C)[n];
            for (int i = 0; i < n; i++)
            {
                var k = (A: (int)Math.Floor(X[i] * c), B: (int)Math.Floor(Y[i] * c), C: (int)Math.Floor(Z[i] * c));
                ou[i] = k;
                if (!cases.TryGetValue(k, out var L)) cases[k] = L = new List<int>();
                L.Add(i);
            }
            var tous = new List<int>[lots];
            void Lot(int l)
            {
                var r = tous[l] = new List<int>();
                for (int i = (int)((long)n * l / lots); i < (int)((long)n * (l + 1) / lots); i++)
                {
                    double x = X[i], y = Y[i], z = Z[i];
                    var (a, b, d) = ou[i];
                    for (int u = a - 1; u <= a + 1; u++)
                        for (int v = b - 1; v <= b + 1; v++)
                            for (int t = d - 1; t <= d + 1; t++)
                            {
                                if (!cases.TryGetValue((u, v, t), out var L)) continue;
                                for (int q = 0; q < L.Count && L[q] < i; q++)
                                {
                                    int j = L[q];
                                    double dx = x - X[j], dy = y - Y[j], dz = z - Z[j];
                                    if (!(dx * dx + dy * dy + dz * dz < 2.25 * e * e) || w[i] + w[j] == 0.0 || proches.Contains(((long)j << 32) | (uint)i)) continue;
                                    r.Add(j); r.Add(i);
                                }
                            }
                }
            }
            if (lots > 1) System.Threading.Tasks.Parallel.For(0, lots, Lot); else Lot(0);
            int m = 0, o = 0;
            foreach (var r in tous) m += r.Count / 2;
            paires = new Liens { I = new int[m], J = new int[m], Q = new double[m], A = new double[m], B = new double[m], Sens = -1 };
            foreach (var r in tous)
                for (int k = 0; k < r.Count; k += 2, o++)
                {
                    int j = r[k], i = r[k + 1];
                    paires.I[o] = j; paires.J[o] = i; paires.Q[o] = e * e;
                    paires.A[o] = 2.0 * w[j] / (w[i] + w[j]); paires.B[o] = 2.0 * w[i] / (w[i] + w[j]);
                }
        }

        internal void Ajouter(int i, double px, double py, double pz, double nx, double ny, double nz)
        {
            if (nPlans == planI.Length)
            {
                Array.Resize(ref planI, 2 * nPlans);
                Array.Resize(ref planN, 8 * nPlans);
            }
            planI[nPlans] = i;
            int o = 4 * nPlans++;
            planN[o] = nx; planN[o + 1] = ny; planN[o + 2] = nz; planN[o + 3] = px * nx + py * ny + pz * nz;
        }

        void Interroger()
        {
            nPlans = 0;
            foreach (var o in obstacles) (o as MurTissu)?.Chercher(X, Y);
            for (int i = 0; i < X.Length; i++)
                foreach (var o in obstacles)
                {
                    if (o is ObstacleTissu m) m.Repondre(this, i, X[i], Y[i], Z[i]);
                    else if (o is CordeTissu c) c.Repondre(this, i, X[i], Y[i], Z[i]);
                    else if (o is MurTissu r) r.Repondre(this, i, X[i], Y[i], Z[i]);
                    else { var p = (double[])o; Ajouter(i, p[0], p[1], p[2], p[3], p[4], p[5]); }
                }
        }

        void Appuyer()
        {
            double e = epaisseur, mu = frottement;
            for (int k = 0; k < nPlans; k++)
            {
                int i = planI[k];
                double nx = planN[4 * k], ny = planN[4 * k + 1], nz = planN[4 * k + 2], x = X[i], y = Y[i], z = Z[i];
                double d = e + planN[4 * k + 3] - x * nx - y * ny - z * nz;
                if (!(d > 0.0) || w[i] == 0.0) continue;
                x += nx * d; y += ny * d; z += nz * d;
                double tx = x - PX[i], ty = y - PY[i], tz = z - PZ[i];
                double q = tx * nx + ty * ny + tz * nz;
                tx -= q * nx; ty -= q * ny; tz -= q * nz;
                q = tx * tx + ty * ty + tz * tz;
                if (q > 0.0)
                {
                    q = mu * d / Math.Sqrt(q);
                    q = q > 1.0 ? 1.0 : q;
                    x -= tx * q; y -= ty * q; z -= tz * q;
                }
                X[i] = x; Y[i] = y; Z[i] = z;
            }
        }
    }

    /// rideau_embrasse.Corde.plans
    public class CordeTissu
    {
        public int Version => 0;

        double z, bande;
        double[] h, dirs;

        public void Regler(double z_, double bande_, double[] h_, double[] dirs_) { z = z_; bande = bande_; h = h_; dirs = dirs_; }

        internal void Repondre(MoteurTissu t, int i, double x, double y, double pz)
        {
            if (Math.Abs(pz - z) > bande) return;
            for (int k = 0; k < h.Length; k++)
            {
                double a = dirs[2 * k], b = dirs[2 * k + 1], e = x * a + y * b - h[k];
                if (e > -0.02) t.Ajouter(i, x - e * a, y - e * b, pz, -a, -b, 0.0);
            }
        }
    }

    /// tissu.ContactMaillage, une fois ses triangles préparés par Python.
    public class ObstacleTissu
    {
        public int Version => 1;

        // par triangle : A, B, C, normale (12), normales des trois sommets et des trois arêtes (18), boîte (6), plan (1), sphère (4)
        const int N = 41, NORMALE = 9, AUTRES = 12, BOITE = 30, PLAN = 36, SPHERE = 37;
        double[] T, boite;
        int[] morceau;
        bool[] fermes;
        double portee, taille;
        readonly Dictionary<(int, int, int), int[]> cases = new Dictionary<(int, int, int), int[]>(), grandes = new Dictionary<(int, int, int), int[]>();
        Dictionary<(int, int), double> cote = new Dictionary<(int, int), double>();
        int[] tous;
        // réponse en cours, par morceau
        double[] pres2, presP, presN;
        readonly List<int> vus = new List<int>();

        public void Regler(double[] triangles, int[] morceaux, int[] fermes_, double[] boite_, double portee_)
        {
            T = triangles; morceau = morceaux; boite = boite_; portee = portee_; taille = 1.2 * portee_;
            fermes = Array.ConvertAll(fermes_, q => q != 0);
            tous = new int[morceaux.Length];
            for (int i = 0; i < tous.Length; i++) tous[i] = i;
            pres2 = new double[fermes.Length]; presP = new double[3 * fermes.Length]; presN = new double[3 * fermes.Length];
        }

        public void DonnerCotes(int[] m, int[] i, double[] s)
        {
            cote = new Dictionary<(int, int), double>();
            for (int k = 0; k < m.Length; k++) cote[(m[k], i[k])] = s[k];
        }

        public int NombreCotes => cote.Count;

        public double[] LireCotes()
        {
            var r = new double[3 * cote.Count];
            int k = 0;
            foreach (var q in cote) { r[k++] = q.Key.Item1; r[k++] = q.Key.Item2; r[k++] = q.Value; }
            return r;
        }

        int[] Trier(int[] L, double c, int x, int y, int z)
        {
            double x0 = x * c, y0 = y * c, z0 = z * c, x1 = x0 + c, y1 = y0 + c, z1 = z0 + c, h = 0.5 * c, cx = x0 + h, cy = y0 + h, cz = z0 + h;
            var r = new List<int>();
            foreach (int t in L)
            {
                int o = t * N, b = o + BOITE, n = o + NORMALE;
                if (T[b] <= x1 && T[b + 3] >= x0 && T[b + 1] <= y1 && T[b + 4] >= y0 && T[b + 2] <= z1 && T[b + 5] >= z0
                    && Math.Abs(T[n] * cx + T[n + 1] * cy + T[n + 2] * cz - T[o + PLAN]) <= h * (Math.Abs(T[n]) + Math.Abs(T[n + 1]) + Math.Abs(T[n + 2])) + portee)
                    r.Add(t);
            }
            return r.ToArray();
        }

        static int Huitieme(int k) => k >> 3;      // la division entière de Python : vers le bas

        int[] Case(int a, int b, int c)
        {
            if (cases.TryGetValue((a, b, c), out var L)) return L;
            var g = (Huitieme(a), Huitieme(b), Huitieme(c));
            if (!grandes.TryGetValue(g, out var G)) grandes[g] = G = Trier(tous, taille * 8, g.Item1, g.Item2, g.Item3);
            return cases[(a, b, c)] = Trier(G, taille, a, b, c);
        }

        internal void Repondre(MoteurTissu moteur, int i, double x, double y, double z)
        {
            if (boite == null || !(boite[0] <= x && x <= boite[3] && boite[1] <= y && y <= boite[4] && boite[2] <= z && z <= boite[5])) return;
            var L = Case((int)Math.Floor(x / taille), (int)Math.Floor(y / taille), (int)Math.Floor(z / taille));
            if (L.Length == 0) return;
            Pres(x, y, z, L);
            if (vus.Count > 1) vus.Sort();
            foreach (int m in vus)
            {
                int o = 3 * m;
                double qx = presP[o], qy = presP[o + 1], qz = presP[o + 2], nx = presN[o], ny = presN[o + 1], nz = presN[o + 2];
                double dx = x - qx, dy = y - qy, dz = z - qz;
                double s = dx * nx + dy * ny + dz * nz >= 0 ? 1.0 : -1.0;
                if (!fermes[m])
                {
                    if (!cote.TryGetValue((m, i), out var s0)) cote[(m, i)] = s0 = s;
                    nx *= s0; ny *= s0; nz *= s0; s *= s0;
                }
                double d = Math.Sqrt(pres2[m]);
                if (d > 1e-6)
                {
                    s /= d;
                    moteur.Ajouter(i, qx, qy, qz, dx * s, dy * s, dz * s);
                }
                else
                {
                    d = Math.Sqrt(nx * nx + ny * ny + nz * nz);
                    if (d == 0.0) d = 1.0;
                    moteur.Ajouter(i, qx, qy, qz, nx / d, ny / d, nz / d);
                }
            }
        }

        void Pres(double x, double y, double z, int[] L)
        {
            double r2 = portee * portee;
            vus.Clear();
            foreach (int t in L)
            {
                int o = t * N, m = morceau[t], nn = o + NORMALE;
                bool vu = vus.Contains(m);
                double b = vu ? pres2[m] : r2;
                double d = T[nn] * x + T[nn + 1] * y + T[nn + 2] * z - T[o + PLAN];
                if (d * d > b) continue;
                double sx = x - T[o + SPHERE], sy = y - T[o + SPHERE + 1], sz = z - T[o + SPHERE + 2], e = T[o + SPHERE + 3];
                d = sx * sx + sy * sy + sz * sz;
                double g = d - b - e * e;
                if (d > b + e * e && g * g > 4.0 * b * e * e) continue;
                int ou = Proche(x, y, z, o, out double qx, out double qy, out double qz);
                double ex = x - qx, ey = y - qy, ez = z - qz, d2 = ex * ex + ey * ey + ez * ez;
                if (!(d2 < b - 1e-15)) continue;
                if (!vu) vus.Add(m);
                pres2[m] = d2;
                presP[3 * m] = qx; presP[3 * m + 1] = qy; presP[3 * m + 2] = qz;
                int q = ou < 0 ? nn : o + AUTRES + 3 * ou;
                presN[3 * m] = T[q]; presN[3 * m + 1] = T[q + 1]; presN[3 * m + 2] = T[q + 2];
            }
        }

        int Proche(double x, double y, double z, int o, out double qx, out double qy, out double qz)
        {
            double ax = T[o], ay = T[o + 1], az = T[o + 2], Bx = T[o + 3], By = T[o + 4], Bz = T[o + 5], Cx = T[o + 6], Cy = T[o + 7], Cz = T[o + 8];
            double ux = Bx - ax, uy = By - ay, uz = Bz - az, vx = Cx - ax, vy = Cy - ay, vz = Cz - az;
            double px = x - ax, py = y - ay, pz = z - az;
            double d1 = ux * px + uy * py + uz * pz, d2 = vx * px + vy * py + vz * pz;
            if (d1 <= 0 && d2 <= 0) { qx = ax; qy = ay; qz = az; return 0; }
            double bx = x - Bx, by = y - By, bz = z - Bz, d3 = ux * bx + uy * by + uz * bz, d4 = vx * bx + vy * by + vz * bz;
            double cx = x - Cx, cy = y - Cy, cz = z - Cz, d5 = ux * cx + uy * cy + uz * cz, d6 = vx * cx + vy * cy + vz * cz;
            if (d3 >= 0 && d4 <= d3) { qx = Bx; qy = By; qz = Bz; return 1; }
            if (d6 >= 0 && d5 <= d6) { qx = Cx; qy = Cy; qz = Cz; return 2; }
            double vc = d1 * d4 - d3 * d2, vb = d5 * d2 - d1 * d6, va = d3 * d6 - d5 * d4, s;
            if (vc <= 0 && d1 >= 0 && d3 <= 0)
            {
                s = d1 / (d1 - d3);
                qx = ax + s * ux; qy = ay + s * uy; qz = az + s * uz; return 3;
            }
            if (vb <= 0 && d2 >= 0 && d6 <= 0)
            {
                s = d2 / (d2 - d6);
                qx = ax + s * vx; qy = ay + s * vy; qz = az + s * vz; return 5;
            }
            if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0)
            {
                s = (d4 - d3) / ((d4 - d3) + (d5 - d6));
                qx = Bx + s * (Cx - Bx); qy = By + s * (Cy - By); qz = Bz + s * (Cz - Bz); return 4;
            }
            s = 1.0 / (va + vb + vc);
            double v = vb * s, ww = vc * s;
            qx = ax + ux * v + vx * ww; qy = ay + uy * v + vy * ww; qz = az + uz * v + vz * ww; return -1;
        }
    }
}
