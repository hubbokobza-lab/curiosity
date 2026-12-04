# -*- coding: utf-8 -*-
"""À lancer dans Rhino 8 ou 9 (Python 3) : convertit les glTF de travail/polyhaven/src en .3dm Rhino 7.

Chaque modèle est importé dans un document vide en mètres, posé au sol et centré sur l'origine,
puis enregistré au format Rhino 7 avec ses textures (travail/polyhaven/3dm/<id>.3dm).
Les modèles déjà convertis sont sautés ; RHINOTHEQUE_FORCER=1 les refait.
"""
import os, json
import Rhino

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..") if "__file__" in globals() \
    else os.path.expanduser("~/Desktop/GDL-Rhino")
TRAVAIL = os.path.join(ROOT, "travail", "polyhaven")


def convertir(pid, forcer=False):
    src_dir = os.path.join(TRAVAIL, "src", pid)
    out = os.path.join(TRAVAIL, "3dm", pid + ".3dm")
    if os.path.exists(out) and not forcer:
        return "déjà"
    gltf = [f for f in os.listdir(src_dir) if f.endswith(".gltf")]
    if not gltf:
        return "pas de glTF"
    doc = Rhino.RhinoDoc.CreateHeadless(None)
    try:
        doc.ModelUnitSystem = Rhino.UnitSystem.Meters
        if not doc.Import(os.path.join(src_dir, gltf[0])):
            return "import refusé"
        objs = [o for o in doc.Objects if o.Geometry is not None]
        if not objs:
            return "vide"
        bb = Rhino.Geometry.BoundingBox.Empty
        for o in objs:
            bb.Union(o.Geometry.GetBoundingBox(True))
        # au sol, centré sur l'origine en plan
        v = Rhino.Geometry.Vector3d(-(bb.Min.X + bb.Max.X) / 2.0, -(bb.Min.Y + bb.Max.Y) / 2.0, -bb.Min.Z)
        if v.Length > 1e-6:
            xf = Rhino.Geometry.Transform.Translation(v)
            for o in objs:
                doc.Objects.Transform(o.Id, xf, True)
        opt = Rhino.FileIO.FileWriteOptions()
        opt.FileVersion = 7
        opt.IncludeBitmapTable = True
        opt.IncludeRenderMeshes = True
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if not doc.WriteFile(out + ".part", opt):
            return "écriture refusée"
        os.replace(out + ".part", out)
        d = bb.Diagonal
        return "ok %.2f x %.2f x %.2f m, %.1f Mo" % (d.X, d.Y, d.Z, os.path.getsize(out) / 1e6)
    finally:
        doc.Dispose()


def tout(forcer=False):
    ids = sorted(os.listdir(os.path.join(TRAVAIL, "src")))
    bilan = {}
    for i, pid in enumerate(ids, 1):
        try:
            r = convertir(pid, forcer)
        except Exception as ex:
            r = "erreur %s" % ex
        bilan[pid] = r
        print("%3d/%d %s : %s" % (i, len(ids), pid, r))
    with open(os.path.join(TRAVAIL, "conversion.json"), "w") as f:
        json.dump(bilan, f, ensure_ascii=False, indent=1)
    return bilan


if __name__ == "__main__":
    tout(os.environ.get("RHINOTHEQUE_FORCER") == "1")
