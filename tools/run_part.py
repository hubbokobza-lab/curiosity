import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gdl import Library, Interpreter, bbox_of

lib = Library(["hsf"], cache_file="cache/index.json")
name = sys.argv[1] if len(sys.argv) > 1 else "Fauteuil 2 27"
part = lib.find(name)
if part is None:
    print("introuvable:", name); sys.exit(1)
sc = Interpreter(lib).run_part(part)
print(part.path)
print("formes:", sc.count_by_kind())
print("bbox:", bbox_of(sc.shapes))
r = sc.report
for k in ("commands", "functions", "variables", "macros"):
    if r[k]: print(k, r[k])
for e in r["errors"][:15]: print("ERR", e)
