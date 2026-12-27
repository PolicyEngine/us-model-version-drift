"""fee_count.py MAIN NOW. By law a homeless person on SSI counts alone and nobody else's income counts for them (POMS SI 01310.140 B.1.b): the SSI rate plus $61, less the rate, plus $20 is $81, and the fees come on top."""
import collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fee_draw as draw
PAYEE = {2024: 54, 2025: 55, 2026: 57, 2027: 59}
main, now = (json.load(open(p)) for p in sys.argv[1:3]); n = collections.Counter(); most = collections.defaultdict(float)
for (y, a), (y2, b) in zip(main, now):
    assert y == y2 and all(abs(a[k][1] - b[k][1]) < .02 for k in a); one = draw.ONE[y]
    for i, f in enumerate(draw.children(y)):
        law = 12 * (81 + PAYEE[y] * (draw.FEES[1][0] in f["fees"]) + min(100, .05 * one) * (draw.FEES[2][0] in f["fees"])); m, w = a[f"c{i}"][0], b[f"c{i}"][0]; far = abs(w - law) - abs(m - law)
        short = "+".join(x.split("_")[-1] for x in f["fees"]) or "no fee"; most[y, short] = max(most[y, short], round(far, 2))
        print("CHILD", y, short, "wages", f["wages"], "SSI a year", b[f"c{i}"][1], "| main", m, "now", w, "law", round(law, 2), "further", round(far, 2))
    for i, f in enumerate(draw.couples(y)):
        law = 972 if max(f["ss"] - 20, 0) < one else 0; m, w, ssi = a[f"a{i}"][0], b[f"a{i}"][0], b[f"a{i}"][1]; r0, r1 = abs(m - law) < .6, abs(w - law) < .6
        n["couples"] += 1; n["both" if r0 and r1 else "only now" if r1 else "only main" if r0 else "neither"] += 1
        if ssi <= 0: n["no SSI in the model"] += 1; n["no SSI in the model, main pays"] += m > 0
        if abs(w - law) > abs(m - law) + .1: n["further"] += 1; print("FURTHER", y, f, "main", m, "now", w, "law", law, "ssi", ssi)
print("largest further, children", dict(most)); print("couples", dict(n))
