"""2024-to-2025 change in SPM poverty, both arms, from sep.py's two yearly outputs: python -B changes.py OUT_2024.json OUT_2025.json
First the stored arm must repeat three published changes. Then the same changes with the withdrawals cut. A size, not a correction."""
import json, sys
KEYS = {"all people": ("spm_poverty_pct", 0.217), "under 18": ("child_spm_poverty_pct", 0.857), "65 and over": ("age_65_plus_spm_poverty_pct", -0.522)}
a, b = (json.load(open(f)) for f in sys.argv[1:3]); assert a["complete"] and b["complete"] and (a["stamp"]["year"], b["stamp"]["year"]) == (2024, 2025)
assert a["stamp"]["model"] == b["stamp"]["model"] and a["stamp"]["dataset_sha256"] == b["stamp"]["dataset_sha256"]; print(a["stamp"]["model"], a["stamp"]["dataset_sha256"][:12])
row = lambda j, arm: next(r for r in j["runs"] if r["arm"] == arm and r["law"] == "current_law")
bad = []
for name, (k, want) in KEYS.items():
    d = {arm: row(b, arm)[k] - row(a, arm)[k] for arm in ("stored", "later_level")}
    print(f"{name:12s} levels stored {row(a,'stored')[k]:.3f} -> {row(b,'stored')[k]:.3f}, cut {row(a,'later_level')[k]:.3f} -> {row(b,'later_level')[k]:.3f} | change stored {d['stored']:+.3f} (published {want:+.3f}), cut {d['later_level']:+.3f}, difference {d['later_level']-d['stored']:+.3f}")
    if abs(d["stored"] - want) > 0.0011: bad.append(name)
sys.exit(f"STOP: the stored arm doesn't repeat the published change for {bad}" if bad else 0)
