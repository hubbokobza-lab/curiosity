import sys, os, time, json, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gdl import Library, Interpreter, bbox_of

lib = Library(["hsf"], cache_file="cache/index.json")
objs = lib.objects()
agg = {k: collections.Counter() for k in ("commands", "functions", "variables", "macros")}
errs = collections.Counter(); rows = []; empty = []
for p in objs:
    t = time.time()
    try:
        sc = Interpreter(lib).run_part(p)
    except Exception as ex:
        errs["CRASH " + str(ex)[:60]] += 1; continue
    bb = bbox_of(sc.shapes)
    if not sc.shapes: empty.append(p.name)
    for k in agg:
        for n in sc.report[k]: agg[k][n] += 1
    for e in sc.report["errors"]: errs[e.split(" : ", 1)[-1][:70]] += 1
    rows.append((p.name, len(sc.shapes), bb, round(time.time() - t, 2)))
print("objets:", len(objs), " sans forme:", len(empty), " avec forme:", len(rows) - len(empty))
for k in agg: print(k, agg[k].most_common(25))
print("erreurs", errs.most_common(15))
json.dump({"empty": empty, "rows": rows}, open("cache/batch.json", "w"), default=str)
