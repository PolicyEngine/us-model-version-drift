"""Monthly limits that the Texas Workforce Commission prints, sizes 1 to 15, by the year whose October starts them."""
T = {
    2020: [3023, 3954, 4884, 5814, 6744, 7675, 7849, 8024, 8198, 8372, 8547, 8721, 8896, 9070, 9244],
    2021: [3145, 4113, 5081, 6049, 7016, 7984, 8166, 8347, 8528, 8710, 8891, 9073, 9254, 9436, 9617],
    2022: [3270, 4276, 5283, 6289, 7295, 8301, 8490, 8679, 8867, 9056, 9245, 9433, 9622, 9811, 9999],
    2023: [3479, 4550, 5621, 6691, 7762, 8833, 9033, 9234, 9435, 9636, 9836, 10037, 10238, 10438, 10639],
    2024: [3802, 4971, 6141, 7311, 8481, 9650, 9870, 10089, 10308, 10528, 10747, 10966, 11186, 11405, 11624],
    2025: [3988, 5216, 6443, 7670, 8897, 10125, 10355, 10585, 10815, 11045, 11275, 11505, 11735, 11965, 12195],
    2026: [4134, 5406, 6678, 7950, 9223, 10494, 10733, 10971, 11210, 11448, 11687, 11925, 12164, 12402, 12641],
}
limit = lambda year, month, size: T[year if month >= 10 else year - 1][size - 1]


def situation(families, year):
    """families: dicts with earners (yearly dollars, one per adult), kids (ages), county, care (yearly bill)."""
    s = {k: {} for k in ("people", "households", "tax_units", "spm_units", "families", "marital_units")}
    y = str(year)
    for i, f in enumerate(families):
        adults = [f"a{i}_{j}" for j in range(len(f["earners"]))]; kids = [f"k{i}_{j}" for j in range(len(f["kids"]))]
        for name, pay in zip(adults, f["earners"]):
            s["people"][name] = {"age": {y: 38}, "employment_income_before_lsr": {y: pay}, "weekly_hours_worked_before_lsr": {y: 40}}
        for name, age in zip(kids, f["kids"]):
            s["people"][name] = {"age": {y: age}, "employment_income_before_lsr": {y: 0}, "weekly_hours_worked_before_lsr": {y: 0}, "childcare_attending_days_per_month": {y: 21 if age < 13 else 0}}
        everyone = adults + kids
        s["households"][f"h{i}"] = {"members": everyone, "state_code": {y: "TX"}, "county": {y: f["county"]}}
        s["tax_units"][f"t{i}"] = {"members": everyone}; s["families"][f"f{i}"] = {"members": everyone}
        s["spm_units"][f"s{i}"] = {"members": everyone, "spm_unit_pre_subsidy_childcare_expenses": {y: f["care"]}}
        s["marital_units"][f"m{i}"] = {"members": adults}
        for name in kids: s["marital_units"][f"m_{name}"] = {"members": [name]}
    return s
