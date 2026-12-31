# -*- coding: utf-8 -*-
"""Moteur de tissu, en Python pur : ni Rhino, ni numpy, ni hasard. Même entrée, même résultat.

Un tissu est une liste de points reliés par des longueurs. À chaque pas, les points avancent (gravité, pression, élan), puis
on corrige leur place pour rendre leurs longueurs aux liens et les sortir de l'obstacle. Mode d'emploi : docs/tissu.md.

    t = Tissu(points, faces, epaisseur=0.004)
    t.tisser()                        les arêtes gardent leur longueur, les plis résistent un peu
    t.pression = 60.0                 Pa ; tissu fermé seulement
    t.contact = contact_plan((0, 0, 0), (0, 0, 1))
    for etat in t.calculer(600):      rend la main régulièrement : afficher, lire Échap
        ...
    t.points()

Le plugin refait ces boucles en C# (plugin/Tissu.cs) : cinquante fois plus vite, mêmes nombres. Toute correction d'ici se fait aussi
là-bas, et tools/test_natif.py compare. Sans le plugin, ce fichier suffit.

Longueurs en mètres, z vers le haut. Employé par les coussins et les rideaux : ne pas changer une signature sans les relancer."""
from __future__ import division
import math
import time
import natif

VERSION_NATIVE = 1            # de plugin/Tissu.cs


def _place(k):
    """X, Y, Z, et la place d'avant (PX, PY, PZ) : des listes, tenues ici ou, pendant qu'il calcule, par le plugin."""
    def lire(self):
        if self._loin:
            self._p = [natif.liste(self._natif.Lire(q)) for q in range(6)]
            self._loin = False
        self._change = True          # la liste rendue peut être modifiée
        return self._p[k]

    def ecrire(self, valeurs):
        lire(self)
        self._p[k] = valeurs
    return property(lire, ecrire)


class Tissu(object):
    """points : [(x, y, z)]. faces : [(a, b, c)], facultatives (pression, tisser()).
    pas : durée d'un pas de calcul (s). masse : kg par m² de tissu, ou liste de kg par point. epaisseur : écart gardé avec
    l'obstacle. frottement : 0 glisse, 1 accroche. amorti : part de l'élan perdue à chaque pas. vitesse_max : m/s."""

    def __init__(self, points, faces=None, masse=0.4, epaisseur=0.004, frottement=0.5, amorti=0.06, pas=1.0 / 240, gravite=(0.0, 0.0, -9.81),
                 vitesse_max=1.5):
        self._natif, self._loin, self._change, self._fixes = natif.moteur("MoteurTissu", VERSION_NATIVE), False, True, True
        self._decrit, self._regles = None, None
        self._p = [[float(p[k]) for p in points] for k in range(3)] + [[], [], []]
        self.n = len(self.X)
        self.faces = [tuple(f) for f in faces or []]
        self.epaisseur, self.frottement, self.amorti, self.pas = epaisseur, frottement, amorti, pas
        self.gravite, self.vitesse_max = gravite, vitesse_max
        self.pression = 0.0            # Pa, vers l'extérieur des faces ; se change entre deux pas
        self.volume_vise = None        # m³ : la pression baisse à l'approche de ce volume et s'annule quand il est atteint
        self.fermete = 1.0             # avec volume_vise : combien la pression monte quand on écrase le tissu
        self.contact = None            # f(i, x, y, z) -> None, un plan ou une liste de plans (px, py, pz, nx, ny, nz)
        self.cadence = 4               # l'obstacle est interrogé tous les n pas ; entre deux, ses plans tangents servent
        self.iterations = 1            # passages sur les liens par pas : 2 pour un tissu moins extensible, deux fois plus long
        self.contact_soi = 0.0         # m : écart gardé entre deux points du même tissu, au moins 0,75 maille ; 0, pas de contact
        self.seuil = 0.02              # m/s : le tissu est au repos quand aucun point ne va plus vite, vingt pas de suite
        self.fait, self.calme, self.vitesse, self.volume = 0, 0, 0.0, 0.0
        self._liens = []               # [paires, longueurs, raideur, sens, le premier point tire sans être tiré]
        self._pret = None
        self._tenus, self._rails, self._plans, self._paires = {}, {}, [], []
        if isinstance(masse, (list, tuple)):
            self.masses = [float(m) for m in masse]
        else:
            P = self.points()
            s = sum(aire(P, f) for f in self.faces) if self.faces else 0.0
            self.masses = [max(1e-6, masse * s / self.n) if s else 0.001] * self.n
        self.arreter()

    X, Y, Z, PX, PY, PZ = _place(0), _place(1), _place(2), _place(3), _place(4), _place(5)

    # ---------------------------------------------------------------- ce qui tient le tissu
    def lier(self, paires, longueurs=None, raideur=1.0, sens=0):
        """Garde la distance entre des points. longueurs : None, celles d'aujourd'hui. raideur : 0 à 1, part de l'écart corrigée par pas.
        sens : 0 dans les deux sens ; 1 empêche seulement de s'allonger (attache lâche) ; -1 seulement de se rapprocher (pli).
        Rend le numéro du groupe, pour raideur() et longueurs()."""
        paires = [(int(a), int(b)) for a, b in paires]
        if longueurs is None:
            longueurs = [self.distance(a, b) for a, b in paires]
        self._liens.append([paires, [float(q) for q in longueurs], float(raideur), sens, False])
        self._pret = None
        return len(self._liens) - 1

    def suspendre(self, appuis, repos=None, jeu=1.01):
        """Un grand tissu pendu s'allonge sous son poids, faute de passages : chaque point est retenu à son appui le plus proche
        (indices de points tenus ou coulissants), à sa distance à plat fois jeu. repos : points du tissu à plat."""
        R, fixes = repos or self.points(), set(appuis)
        P = [(min((_dist(R[a], R[i]), a) for a in appuis)[1], i) for i in range(self.n) if i not in fixes]
        g = self.lier(P, [_dist(R[a], R[i]) * jeu for a, i in P], 1.0, 1)
        self._liens[g][4] = True
        return g

    def raideur(self, groupe, valeur):
        self._liens[groupe][2] = float(valeur)
        self._pret = None

    def longueurs(self, groupe, valeurs=None):
        """Longueurs de repos d'un groupe ; avec valeurs, les remplace (froncer un bord, faire rétrécir)."""
        if valeurs is not None:
            self._liens[groupe][1] = [float(q) for q in valeurs]
            self._pret = None
        return list(self._liens[groupe][1])

    def tisser(self, raideur=1.0, flexion=0.05, repos=None):
        """Liens tirés des faces : les arêtes, et la distance entre les deux sommets opposés de chaque arête (flexion).
        repos : points du tissu à plat, si sa forme de départ n'est pas sa forme de repos. Rend (groupe des arêtes, groupe de flexion)."""
        R = repos or self.points()
        A, P = aretes(self.faces)
        a = self.lier(A, [_dist(R[i], R[j]) for i, j in A], raideur)
        f = self.lier(P, [_dist(R[i], R[j]) for i, j in P], flexion, -1) if flexion else None
        return a, f

    def tenir(self, i, point=None):
        """Fixe un point, où il est ou en point. À rappeler pour le déplacer pendant le calcul."""
        self._tenus[i] = tuple(float(q) for q in point) if point else (self.X[i], self.Y[i], self.Z[i])
        self._rails.pop(i, None)
        self._pret, self._fixes = None, True

    def lacher(self, i):
        self._tenus.pop(i, None)
        self._rails.pop(i, None)
        self._pret, self._fixes = None, True

    def glisser(self, i, a, b):
        """Le point coulisse sur le segment a b (tringle, rail)."""
        self._rails[i] = (tuple(float(q) for q in a), tuple(float(q) for q in b))
        self._tenus.pop(i, None)
        self._fixes = True

    # ---------------------------------------------------------------- lire et écrire
    def points(self):
        return list(zip(self.X, self.Y, self.Z))

    def placer(self, points):
        """Impose la place des points, sans élan."""
        for i, p in enumerate(points):
            self.X[i], self.Y[i], self.Z[i] = float(p[0]), float(p[1]), float(p[2])
        self.arreter()

    def deplacer(self, dx, dy, dz):
        self.placer([(x + dx, y + dy, z + dz) for x, y, z in self.points()])

    def arreter(self):
        """Supprime l'élan et oublie l'obstacle."""
        self.PX, self.PY, self.PZ = list(self.X), list(self.Y), list(self.Z)
        self._plans, self._paires, self.calme, self._neuf = [], [], 0, True

    def distance(self, a, b):
        return math.sqrt((self.X[a] - self.X[b]) ** 2 + (self.Y[a] - self.Y[b]) ** 2 + (self.Z[a] - self.Z[b]) ** 2)

    @property
    def au_repos(self):
        return self.calme >= 20

    # ---------------------------------------------------------------- calcul
    def calculer(self, pas_max=600, tranche=0.04):
        """Avance jusqu'au repos, au plus pas_max pas, et rend la main environ toutes les tranche secondes avec
        {"pas", "part" (0 à 1), "vitesse", "volume", "repos"}. La tranche change le rythme de l'affichage, jamais le résultat."""
        debut, t0 = self.fait, time.time()
        while self.fait - debut < pas_max and not self.au_repos:
            if self._natif is not None:
                self._avancer_natif(pas_max - (self.fait - debut), tranche, True)
            else:
                self.avancer(1)
            if time.time() - t0 > tranche:
                yield self.etat(self.fait - debut, pas_max)
                t0 = time.time()
        yield self.etat(self.fait - debut, pas_max)

    def etat(self, fait, total):
        return {"pas": fait, "part": 1.0 if self.au_repos else min(1.0, fait / float(max(1, total))), "vitesse": self.vitesse, "volume": self.volume,
                "repos": self.au_repos}

    def finir(self, pas_max=600):
        """calculer() d'une traite ; rend les points."""
        for _e in self.calculer(pas_max, 1e9):
            pass
        return self.points()

    def avancer(self, pas=1):
        if self._natif is not None:
            while pas > 0:
                pas -= self._avancer_natif(pas, 1e6, False)
            return
        for _k in range(pas):
            if self._pret is None:
                self._preparer()
            self._elan()
            if self.pression and self.faces:
                self._gonfler()
            for _q in range(self.iterations):
                for liens, sens in self._pret:
                    _longueurs(self.X, self.Y, self.Z, liens, sens)
            if self.contact_soi:
                if self.fait % self.cadence == 0 or self._neuf:
                    self._paires = self._voisins()
                _longueurs(self.X, self.Y, self.Z, self._paires, -1)
            if self.contact:
                if self.fait % self.cadence == 0 or self._neuf:
                    self._interroger()
                self._appuyer()
            self._neuf = False
            for i, (x, y, z) in self._tenus.items():
                self.X[i], self.Y[i], self.Z[i] = x, y, z
            for i, (a, b) in self._rails.items():
                self.X[i], self.Y[i], self.Z[i] = _sur_segment((self.X[i], self.Y[i], self.Z[i]), a, b)
            self.fait += 1
            self.calme = self.calme + 1 if self.vitesse < self.seuil else 0

    def _avancer_natif(self, pas, secondes, repos):
        """Fait avancer le moteur du plugin ; rend le nombre de pas faits. Ne lui redonne que ce qui a changé."""
        m = self._natif
        if self._pret is None:
            self._preparer()
            m.Preparer(natif.reels(self._w), natif.entiers([i for f in self.faces for i in f]), self._maille, self._poids)
            for L, sens in self._pret:
                C = list(zip(*L)) or [()] * 5
                m.Lier(natif.entiers(C[0]), natif.entiers(C[1]), natif.reels(C[2]), natif.reels(C[3]), natif.reels(C[4]), sens)
        if self._fixes:
            T, R = sorted(self._tenus), sorted(self._rails)
            m.Tenir(natif.entiers(T), natif.reels([c for i in T for c in self._tenus[i]]),
                    natif.entiers(R), natif.reels([c for i in R for p in self._rails[i] for c in p]))
            self._fixes = False
        regles = [float(q) for q in (self.epaisseur, self.frottement, self.amorti, self.pas) + tuple(self.gravite) + (
            self.vitesse_max, self.pression, self.volume_vise or 0.0, self.fermete, self.cadence, self.iterations, self.contact_soi, self.seuil)]
        if regles != self._regles:
            self._regles = regles
            m.Regler(natif.reels(regles))
        if self.contact_soi and getattr(self, "_proches", None) is None:
            self._voisins_du_tissu()
            P = sorted(self._proches)
            m.Eloigner(natif.entiers([a for a, _b in P]), natif.entiers([b for _a, b in P]))
        if self._neuf:
            m.Oublier()
            self._neuf = False
        decrire = getattr(self.contact, "natif", None)
        if self.contact is not self._decrit or getattr(self.contact, "mobile", False):
            m.Contact(bool(self.contact), decrire is not None)
            if decrire is not None:
                decrire(m)
            self._decrit = self.contact
        elif decrire is not None and hasattr(self.contact, "rappeler"):
            self.contact.rappeler()
        m.Fait, m.Calme = self.fait, self.calme
        if self._change and not self._loin:
            m.Placer(*[natif.reels(q) for q in self._p])
            self._change = False
        n = m.Avancer(pas, 1000.0 * secondes, repos)
        self._loin = True
        while m.AttendPlans:                 # obstacle décrit en Python seulement : lui seul est lu ici, au milieu du pas
            self._interroger()
            m.DonnerPlans(natif.entiers([p[0] for p in self._plans]), natif.reels([c for p in self._plans for c in p[1:]]))
            n += m.Avancer(pas - n, 1000.0 * secondes, repos)
            self._loin, self._change = True, False
        self.fait, self.calme, self.vitesse, self.volume = m.Fait, m.Calme, m.Vitesse, m.Volume
        return n

    def _preparer(self):
        w = [0.0 if i in self._tenus else 1.0 / m for i, m in enumerate(self.masses)]
        self._w = w
        self._pret = []
        for paires, longs, k, sens, tire in self._liens:
            L = []
            for (i, j), q in zip(paires, longs):
                a = 0.0 if tire else w[i]
                s = a + w[j]
                if s > 0.0 and k > 0.0:
                    L.append((i, j, q * q, 2.0 * k * a / s, 2.0 * k * w[j] / s))
            self._pret.append((_battre(L), sens))
        A = aretes(self.faces)[0]
        self._maille = sum(self.distance(a, b) for a, b in A) / len(A) if A else 0.0
        P = self.points()
        self._poids = sum(self.masses) / max(1e-9, sum(aire(P, f) for f in self.faces)) if A else 1.0

    def _elan(self):
        X, Y, Z, PX, PY, PZ, h = self.X, self.Y, self.Z, self.PX, self.PY, self.PZ, self.pas
        gx, gy, gz = [q * h * h for q in self.gravite]
        garde, limite, vmax = 1.0 - self.amorti, (self.vitesse_max * h) * (self.vitesse_max * h), 0.0
        for i in range(self.n):
            x, y, z = X[i], Y[i], Z[i]
            vx, vy, vz = x - PX[i], y - PY[i], z - PZ[i]
            v = vx * vx + vy * vy + vz * vz
            if v > vmax:
                vmax = v
            if v > limite:
                v = garde * math.sqrt(limite / v)
                vx, vy, vz = vx * v, vy * v, vz * v
            else:
                vx, vy, vz = vx * garde, vy * garde, vz * garde
            PX[i], PY[i], PZ[i] = x, y, z
            X[i], Y[i], Z[i] = x + vx + gx, y + vy + gy, z + vz + gz
        self.vitesse = math.sqrt(vmax) / h if self.fait else self.vitesse_max

    def _gonfler(self):
        X, Y, Z, w = self.X, self.Y, self.Z, self._w
        ox, oy, oz = X[0], Y[0], Z[0]
        N, v = [], 0.0
        for a, b, c in self.faces:
            ax, ay, az = X[a], Y[a], Z[a]
            ux, uy, uz, vx, vy, vz = X[b] - ax, Y[b] - ay, Z[b] - az, X[c] - ax, Y[c] - ay, Z[c] - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            N.append((a, b, c, nx, ny, nz))
            v += (ax - ox) * nx + (ay - oy) * ny + (az - oz) * nz
        self.volume = v / 6.0
        p = self.pression
        if self.volume_vise:
            p *= max(-0.5, min(4.0, self.fermete * 10.0 * (self.volume_vise / max(self.volume, self.volume_vise * 0.05) - 1.0)))
        # une poussée de plus d'un dixième de maille par pas fait éclater le tissu : on la bride
        a = p * self.pas * self.pas / self._poids
        if abs(a) > 0.1 * self._maille:
            p *= 0.1 * self._maille / abs(a)
        k = p * self.pas * self.pas / 6.0
        for a, b, c, nx, ny, nz in N:
            nx, ny, nz = nx * k, ny * k, nz * k
            q = w[a]
            X[a] += nx * q
            Y[a] += ny * q
            Z[a] += nz * q
            q = w[b]
            X[b] += nx * q
            Y[b] += ny * q
            Z[b] += nz * q
            q = w[c]
            X[c] += nx * q
            Y[c] += ny * q
            Z[c] += nz * q

    def _interroger(self):
        f, X, Y, Z, P = self.contact, self.X, self.Y, self.Z, []
        for i in range(self.n):
            r = f(i, X[i], Y[i], Z[i])
            if r:
                for q in [r] if isinstance(r, tuple) else r:
                    P.append((i, q[3], q[4], q[5], q[0] * q[3] + q[1] * q[4] + q[2] * q[5]))
        self._plans = P

    def _appuyer(self):
        X, Y, Z, PX, PY, PZ, e, mu, w = self.X, self.Y, self.Z, self.PX, self.PY, self.PZ, self.epaisseur, self.frottement, self._w
        for i, nx, ny, nz, c in self._plans:
            x, y, z = X[i], Y[i], Z[i]
            d = e + c - x * nx - y * ny - z * nz
            if d > 0.0 and w[i]:
                x, y, z = x + nx * d, y + ny * d, z + nz * d
                tx, ty, tz = x - PX[i], y - PY[i], z - PZ[i]
                q = tx * nx + ty * ny + tz * nz
                tx, ty, tz = tx - q * nx, ty - q * ny, tz - q * nz
                q = tx * tx + ty * ty + tz * tz
                if q > 0.0:
                    q = mu * d / math.sqrt(q)
                    q = 1.0 if q > 1.0 else q
                    x, y, z = x - tx * q, y - ty * q, z - tz * q
                X[i], Y[i], Z[i] = x, y, z

    def _voisins_du_tissu(self):
        A, P = aretes(self.faces)
        self._proches = set(A) | set((min(p), max(p)) for p in P)
        for paires, _l, _k, _s, _t in self._liens:
            self._proches |= set((min(p), max(p)) for p in paires)

    def _voisins(self):
        """Paires de points proches qui ne sont pas voisins dans le tissu."""
        if getattr(self, "_proches", None) is None:
            self._voisins_du_tissu()
        X, Y, Z, e, w = self.X, self.Y, self.Z, self.contact_soi, self._w
        c, cases, out = 1.0 / (1.5 * e), {}, []
        cles = [(int(math.floor(X[i] * c)), int(math.floor(Y[i] * c)), int(math.floor(Z[i] * c))) for i in range(self.n)]
        for i in range(self.n):
            a, b, d = cles[i]
            for u in (a - 1, a, a + 1):
                for v in (b - 1, b, b + 1):
                    for t in (d - 1, d, d + 1):
                        for j in cases.get((u, v, t), ()):
                            dx, dy, dz = X[i] - X[j], Y[i] - Y[j], Z[i] - Z[j]
                            if dx * dx + dy * dy + dz * dz < 2.25 * e * e and (j, i) not in self._proches and w[i] + w[j]:
                                out.append((j, i, e * e, 2.0 * w[j] / (w[i] + w[j]), 2.0 * w[i] / (w[i] + w[j])))
            cases.setdefault(cles[i], []).append(i)
        return out


def _battre(L):
    """Mélange fixe (sans module random : même suite dans tous les Python). Dans l'ordre des faces, chaque passage tirerait le tissu du même côté."""
    g = 12345
    for i in range(len(L) - 1, 0, -1):
        g = (g * 1103515245 + 12345) & 0x7fffffff
        j = (g >> 8) % (i + 1)
        L[i], L[j] = L[j], L[i]
    return L


def _longueurs(X, Y, Z, L, sens):
    """Rend leur longueur aux liens, l'un après l'autre. Sans racine carrée : (l² - d²) / (2 (l² + d²)) vaut l'écart au premier ordre."""
    if sens:
        for i, j, q, a, b in L:
            dx, dy, dz = X[j] - X[i], Y[j] - Y[i], Z[j] - Z[i]
            s = dx * dx + dy * dy + dz * dz
            if (s > q) if sens > 0 else (s < q):
                s = q / (s + q) - 0.5
                dx, dy, dz = dx * s, dy * s, dz * s
                X[i] -= dx * a
                Y[i] -= dy * a
                Z[i] -= dz * a
                X[j] += dx * b
                Y[j] += dy * b
                Z[j] += dz * b
        return
    for i, j, q, a, b in L:
        dx, dy, dz = X[j] - X[i], Y[j] - Y[i], Z[j] - Z[i]
        s = q / (dx * dx + dy * dy + dz * dz + q) - 0.5
        dx, dy, dz = dx * s, dy * s, dz * s
        X[i] -= dx * a
        Y[i] -= dy * a
        Z[i] -= dz * a
        X[j] += dx * b
        Y[j] += dy * b
        Z[j] += dz * b


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _produit(P, f):
    a, b, c = P[f[0]], P[f[1]], P[f[2]]
    ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - a[0], c[1] - a[1], c[2] - a[2]
    return uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx


def aire(P, f):
    n = _produit(P, f)
    return 0.5 * math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)


def volume(P, faces):
    """Volume enfermé par des triangles tournés vers l'extérieur."""
    o = P[0]
    return sum((P[f[0]][0] - o[0]) * n[0] + (P[f[0]][1] - o[1]) * n[1] + (P[f[0]][2] - o[2]) * n[2] for f in faces for n in [_produit(P, f)]) / 6.0


def aretes(faces):
    """(arêtes [(a, b)] avec a < b, sommets opposés [(c, d)] des arêtes communes à deux faces), dans l'ordre des faces."""
    vus, A, P = {}, [], []
    for a, b, c in faces:
        for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
            q = (i, j) if i < j else (j, i)
            if q in vus:
                if vus[q] != k:
                    P.append((vus[q], k))
            else:
                vus[q] = k
                A.append(q)
    return A, P


def bords(faces):
    """Arêtes portées par une seule face ; liste vide, le tissu est fermé."""
    n = {}
    for f in faces:
        for i in range(3):
            q = (min(f[i], f[i - 1]), max(f[i], f[i - 1]))
            n[q] = n.get(q, 0) + 1
    return sorted(q for q in n if n[q] == 1)


def affiner(faces, n):
    """Chaque triangle en quatre. Rend (faces, milieux) : les points n, n+1… sont au milieu des paires de milieux ;
    au code appelant de les placer (points, points à plat, coordonnées d'image)."""
    rang, milieux, F = {}, [], []

    def m(a, b):
        q = (min(a, b), max(a, b))
        if q not in rang:
            rang[q] = n + len(milieux)
            milieux.append(q)
        return rang[q]
    for a, b, c in faces:
        d, e, f = m(a, b), m(b, c), m(c, a)
        F += [(a, d, f), (d, b, e), (f, e, c), (d, e, f)]
    return F, milieux


def milieux(P, paires):
    """P suivi du milieu de chaque paire (voir affiner)."""
    return list(P) + [tuple((u + v) * 0.5 for u, v in zip(P[a], P[b])) for a, b in paires]


def _sur_segment(p, a, b):
    d = [b[k] - a[k] for k in range(3)]
    q = d[0] * d[0] + d[1] * d[1] + d[2] * d[2]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] + (p[2] - a[2]) * d[2]) / q)) if q else 0.0
    return a[0] + d[0] * t, a[1] + d[1] * t, a[2] + d[2] * t


# ----------------------------------------------------------------------------
# Obstacles
# ----------------------------------------------------------------------------
def contact_plan(point, normale):
    """Demi-espace : rien ne passe sous le plan."""
    q = math.sqrt(sum(c * c for c in normale))
    r = tuple(float(c) for c in point) + tuple(c / q for c in normale)

    def f(i, x, y, z):
        return r
    f.natif = lambda moteur: moteur.Plan(*r)
    return f


def contacts(*fonctions):
    """Réunit plusieurs obstacles."""
    fonctions = [f for f in fonctions if f]

    def f(i, x, y, z):
        out = []
        for g in fonctions:
            r = g(i, x, y, z)
            if r:
                out += [r] if isinstance(r, tuple) else r
        return out
    if all(hasattr(g, "natif") for g in fonctions):
        f.natif = lambda moteur: [g.natif(moteur) for g in fonctions]
        f.rappeler = lambda: [g.rappeler() for g in fonctions if hasattr(g, "rappeler")]
    return f


class ContactMaillage(object):
    """Obstacle en triangles, sans Rhino : le point le plus proche de chaque morceau, à moins de portee.
    maillages : [(points, faces)]. Un morceau fermé repousse vers son dehors, quel que soit le sens de ses faces ; un morceau
    ouvert (une feuille, une surface) repousse du côté où chaque point s'est présenté. zone : (xmin, ymin, zmin, xmax, ymax, zmax),
    ce qui est hors de cette boîte est ignoré. La grille se construit à mesure des questions : un gros meuble ne coûte que là où
    le tissu passe."""

    def __init__(self, maillages, portee=0.025, zone=None):
        self._natif, self._cote, self._loin = None, {}, False
        self.portee = portee
        self.T, self.fermes = [], []
        for P, F in maillages:
            for S, G in morceaux(P, F):
                self._ajouter(S, G, zone)
        self.taille = 1.2 * portee
        self.cases, self.grandes = {}, {}
        b = [t[5] for t in self.T]           # boîte de tout ce qui repousse, portée comprise ; None s'il n'y a rien
        self.boite = tuple(min(q[k] for q in b) for k in range(3)) + tuple(max(q[k] for q in b) for k in range(3, 6)) if b else None

    def _ajouter(self, P, F, zone):
        if zone and any(max(p[k] for p in P) < zone[k] - self.portee or min(p[k] for p in P) > zone[k + 3] + self.portee for k in range(3)):
            return
        F = [f for f in F if len(set(f)) == 3 and aire(P, f) > 1e-14]
        if not F:
            return
        ferme = not bords(F)
        if ferme and volume(P, F) < 0:
            F = [(a, c, b) for a, b, c in F]
        m = len(self.fermes)
        self.fermes.append(ferme)
        NF, NS, NA = [], [[0.0] * 3 for _p in P], {}
        for f in F:
            n = _produit(P, f)
            q = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
            n = (n[0] / q, n[1] / q, n[2] / q)
            NF.append(n)
            for i in range(3):               # normales des sommets pondérées par l'angle : le signe est juste sur les arêtes et les pointes
                a, b, c = P[f[i]], P[f[(i + 1) % 3]], P[f[i - 1]]
                u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
                cs = sum(u[k] * v[k] for k in range(3)) / ((_dist(a, b) * _dist(a, c)) or 1.0)
                w = math.acos(max(-1.0, min(1.0, cs)))
                for k in range(3):
                    NS[f[i]][k] += w * n[k]
                e = NA.setdefault((min(f[i], f[(i + 1) % 3]), max(f[i], f[(i + 1) % 3])), [0.0] * 3)
                for k in range(3):
                    e[k] += n[k]
        r = self.portee
        for f, n in zip(F, NF):
            A, B, C = [P[i] for i in f]
            b = tuple(min(A[k], B[k], C[k]) - r for k in range(3)) + tuple(max(A[k], B[k], C[k]) + r for k in range(3))
            if zone and any(b[k + 3] < zone[k] or b[k] > zone[k + 3] for k in range(3)):
                continue
            o = tuple((b[k] + b[k + 3]) / 2.0 for k in range(3))
            o += (max(_dist(o, q) for q in (A, B, C)),)
            e = [NA[(min(f[i], f[j]), max(f[i], f[j]))] for i, j in ((0, 1), (1, 2), (2, 0))]
            self.T.append((A, B, C, n, (NS[f[0]], NS[f[1]], NS[f[2]], e[0], e[1], e[2]), b, m, n[0] * A[0] + n[1] * A[1] + n[2] * A[2], o))

    @property
    def cote(self):
        """{(morceau, point): 1.0 ou -1.0}, le côté où chaque point s'est présenté à une feuille. Le plugin tient le sien pendant le calcul."""
        if self._loin:
            q = natif.liste(self._natif.LireCotes())
            self._cote = dict(((int(q[k]), int(q[k + 1])), q[k + 2]) for k in range(0, len(q), 3))
            self._loin = False
        return self._cote

    @cote.setter
    def cote(self, valeur):
        self._cote, self._loin = valeur, False

    def natif(self, moteur):
        """Donne ses triangles au plugin, une fois, et s'ajoute aux obstacles de moteur."""
        if self._natif is None:
            self._natif = natif.moteur("ObstacleTissu", VERSION_NATIVE)
            D = []
            for A, B, C, n, N, b, _m, p, o in self.T:
                D += A
                D += B
                D += C
                D += n
                for q in N:
                    D += q
                D += b
                D.append(p)
                D += o
            self._natif.Regler(natif.reels(D), natif.entiers([t[6] for t in self.T]), natif.entiers([int(q) for q in self.fermes]),
                               natif.reels(self.boite) if self.boite else None, self.portee)
        self.rappeler()
        moteur.Obstacle(self._natif)

    def rappeler(self):
        """Les côtés connus ici, avant que le plugin reprenne la main."""
        if self._natif is not None and not self._loin and not all(self.fermes):
            C = list(self._cote.items())
            self._natif.DonnerCotes(natif.entiers([q[0][0] for q in C]), natif.entiers([q[0][1] for q in C]), natif.reels([q[1] for q in C]))
            self._loin = True

    def _trier(self, L, c, x, y, z):
        """Triangles de L qui touchent la case (x, y, z) de côté c, portée comprise."""
        x0, y0, z0 = x * c, y * c, z * c
        x1, y1, z1 = x0 + c, y0 + c, z0 + c
        h, out = 0.5 * c, []
        cx, cy, cz = x0 + h, y0 + h, z0 + h
        for t in L:
            b = t[5]
            if b[0] <= x1 and b[3] >= x0 and b[1] <= y1 and b[4] >= y0 and b[2] <= z1 and b[5] >= z0:
                n = t[3]
                if abs(n[0] * cx + n[1] * cy + n[2] * cz - t[7]) <= h * (abs(n[0]) + abs(n[1]) + abs(n[2])) + self.portee:
                    out.append(t)
        return out

    def _case(self, k):
        g = (k[0] // 8, k[1] // 8, k[2] // 8)
        L = self.grandes.get(g)
        if L is None:
            L = self.grandes[g] = self._trier(self.T, self.taille * 8, *g)
        L = self.cases[k] = self._trier(L, self.taille, *k)
        return L

    def __call__(self, i, x, y, z):
        c = self.taille
        k = (int(math.floor(x / c)), int(math.floor(y / c)), int(math.floor(z / c)))
        L = self.cases.get(k)
        if L is None:
            L = self._case(k)
        if not L:
            return None
        pres, out = self._pres(x, y, z, L), []
        for m in sorted(pres):
            d2, q, n = pres[m]
            dx, dy, dz = x - q[0], y - q[1], z - q[2]
            s = 1.0 if dx * n[0] + dy * n[1] + dz * n[2] >= 0 else -1.0
            if not self.fermes[m]:
                # une feuille n'a pas de dedans : son bon côté est celui où le point est arrivé (sans mémoire : celui où il est)
                s0 = s if i is None else self.cote.setdefault((m, i), s)
                n, s = (n[0] * s0, n[1] * s0, n[2] * s0), s * s0
            d = math.sqrt(d2)
            if d > 1e-6:
                s /= d
                out.append((q[0], q[1], q[2], dx * s, dy * s, dz * s))
            else:
                d = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) or 1.0
                out.append((q[0], q[1], q[2], n[0] / d, n[1] / d, n[2] / d))
        return out

    def _pres(self, x, y, z, L):
        """{morceau: (distance², point le plus proche, normale)} à moins de la portée. Le plan puis la sphère de chaque triangle
        écartent sans calcul ceux qui ne peuvent pas être plus proches."""
        pres, r2 = {}, self.portee ** 2
        for t in L:
            m, n = t[6], t[3]
            b = pres[m][0] if m in pres else r2
            d = n[0] * x + n[1] * y + n[2] * z - t[7]
            if d * d > b:
                continue
            o = t[8]
            dx, dy, dz = x - o[0], y - o[1], z - o[2]
            d = dx * dx + dy * dy + dz * dz
            e = o[3]
            g = d - b - e * e
            if d > b + e * e and g * g > 4.0 * b * e * e:      # sqrt(d) > sqrt(b) + e
                continue
            q, ou, d2 = _proche(x, y, z, t)
            if d2 < b - 1e-15:
                pres[m] = (d2, q, n if ou < 0 else t[4][ou])
        return pres

    def enfoncement(self, x, y, z):
        """De combien un point est entré dans un morceau fermé (m, au plus la portée) ; 0 dehors."""
        d = 0.0
        for q, m in self._signes(x, y, z):
            if self.fermes[m] and q < 0:
                d = max(d, -q)
        return d

    def _signes(self, x, y, z):
        c = self.taille
        k = (int(math.floor(x / c)), int(math.floor(y / c)), int(math.floor(z / c)))
        pres = self._pres(x, y, z, self.cases[k] if k in self.cases else self._case(k))
        return [(math.sqrt(d) * (1.0 if (x - q[0]) * n[0] + (y - q[1]) * n[1] + (z - q[2]) * n[2] >= 0 else -1.0), m)
                for m in sorted(pres) for d, q, n in [pres[m]]]


class Obstacles(object):
    """Plusieurs ContactMaillage à la fois : le support, préparé une fois, et les pièces molles déjà posées. zone : comme
    ContactMaillage ; ceux qui n'y sont pas sont laissés de côté."""

    def __init__(self, liste, zone=None):
        self.L = [o for o in liste if o.boite and not (zone and any(o.boite[k] > zone[k + 3] or o.boite[k + 3] < zone[k] for k in range(3)))]
        self.oublier()

    def oublier(self):
        """À appeler avant chaque pièce : le côté d'une feuille est retenu point par point."""
        for o in self.L:
            o.cote = {}

    def heriter(self, milieux, n):
        """Après un affinage : le point n + k, au milieu de l'arête milieux[k], prend le côté de ses parents."""
        for o in self.L:
            for m in set(q[0] for q in o.cote):
                for k, (a, b) in enumerate(milieux):
                    s = o.cote.get((m, a), o.cote.get((m, b)))
                    if s is not None:
                        o.cote[(m, n + k)] = s

    def natif(self, moteur):
        for o in self.L:
            o.natif(moteur)

    def rappeler(self):
        for o in self.L:
            o.rappeler()

    def _pres(self, x, y, z):
        return [(j, o) for j, o in enumerate(self.L) if o.boite[0] <= x <= o.boite[3] and o.boite[1] <= y <= o.boite[4] and o.boite[2] <= z <= o.boite[5]]

    def __call__(self, i, x, y, z):
        out = None
        for _j, o in self._pres(x, y, z):
            r = o(i, x, y, z)
            if r:
                out = r if out is None else out + r
        return out

    def enfoncement(self, x, y, z):
        return max([o.enfoncement(x, y, z) for _j, o in self._pres(x, y, z)] or [0.0])

    def signes(self, x, y, z):
        """[(distance signée, morceau, fermé)] de ce qui est à moins de la portée."""
        return [(q, (j, m), o.fermes[m]) for j, o in self._pres(x, y, z) for q, m in o._signes(x, y, z)]


def _proche(x, y, z, t):
    """Point le plus proche sur un triangle : (point, où, distance²) ; où : -1 la face, 0 à 2 un sommet, 3 à 5 une arête."""
    A, B, C = t[0], t[1], t[2]
    ax, ay, az = A
    ux, uy, uz, vx, vy, vz = B[0] - ax, B[1] - ay, B[2] - az, C[0] - ax, C[1] - ay, C[2] - az
    px, py, pz = x - ax, y - ay, z - az
    d1, d2 = ux * px + uy * py + uz * pz, vx * px + vy * py + vz * pz
    if d1 <= 0 and d2 <= 0:
        q, ou = A, 0
    else:
        bx, by, bz = x - B[0], y - B[1], z - B[2]
        d3, d4 = ux * bx + uy * by + uz * bz, vx * bx + vy * by + vz * bz
        cx, cy, cz = x - C[0], y - C[1], z - C[2]
        d5, d6 = ux * cx + uy * cy + uz * cz, vx * cx + vy * cy + vz * cz
        if d3 >= 0 and d4 <= d3:
            q, ou = B, 1
        elif d6 >= 0 and d5 <= d6:
            q, ou = C, 2
        else:
            vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
            if vc <= 0 and d1 >= 0 and d3 <= 0:
                s = d1 / (d1 - d3)
                q, ou = (ax + s * ux, ay + s * uy, az + s * uz), 3
            elif vb <= 0 and d2 >= 0 and d6 <= 0:
                s = d2 / (d2 - d6)
                q, ou = (ax + s * vx, ay + s * vy, az + s * vz), 5
            elif va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
                s = (d4 - d3) / ((d4 - d3) + (d5 - d6))
                q, ou = (B[0] + s * (C[0] - B[0]), B[1] + s * (C[1] - B[1]), B[2] + s * (C[2] - B[2])), 4
            else:
                s = 1.0 / (va + vb + vc)
                v, w = vb * s, vc * s
                q, ou = (ax + ux * v + vx * w, ay + uy * v + vy * w, az + uz * v + vz * w), -1
    dx, dy, dz = x - q[0], y - q[1], z - q[2]
    return q, ou, dx * dx + dy * dy + dz * dz


def morceaux(P, faces, tol=1e-6):
    """Sépare un maillage en morceaux qui ne se touchent pas : [(points, triangles)]. Sommets confondus soudés, polygones coupés."""
    rang, S, renvoi = {}, [], []
    for p in P:
        k = tuple(int(round(c / tol)) for c in p)
        if k not in rang:
            rang[k] = len(S)
            S.append(tuple(float(c) for c in p))
        renvoi.append(rang[k])
    F = []
    for f in faces:
        f = [renvoi[i] for i in f]
        for i in range(1, len(f) - 1):
            if len(set((f[0], f[i], f[i + 1]))) == 3:
                F.append((f[0], f[i], f[i + 1]))
    pere = list(range(len(S)))

    def tete(i):
        while pere[i] != i:
            pere[i] = pere[pere[i]]
            i = pere[i]
        return i
    for a, b, c in F:
        pere[tete(b)] = tete(a)
        pere[tete(c)] = tete(a)
    lots = {}
    for f in F:
        lots.setdefault(tete(f[0]), []).append(f)
    out = []
    for k in sorted(lots):
        r = {}
        G = [tuple(r.setdefault(i, len(r)) for i in f) for f in lots[k]]
        out.append(([S[i] for i in sorted(r, key=r.get)], G))
    return out
