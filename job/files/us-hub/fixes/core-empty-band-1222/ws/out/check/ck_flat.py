"""Make a copy of the change that keeps each bracket's loaded values in one flat dictionary of plain values."""
import pathlib, sys
f = pathlib.Path(sys.argv[1]) / "policyengine_core/parameters/parameter_scale.py"; t = f.read_text()
def swap(old, new):
    global t
    assert t.count(old) == 1, (t.count(old), old); t = t.replace(old, new)
swap('''    history = (bracket.loaded_values or {}).get(component)
''', '''    history = {
        key.split()[1]: value
        for key, value in (bracket.loaded_values or {}).items()
        if key.startswith(component + " ")
    }
''')
swap('''            bracket.loaded_values = _values_by_date(bracket)
            if issue := _bracket_issue(bracket.loaded_values):
''', '''            histories = _values_by_date(bracket)
            bracket.loaded_values = {
                f"{key} {date}": value
                for key, history in histories.items()
                for date, value in history.items()
            }
            if issue := _bracket_issue(histories):
''')
f.write_text(t)
