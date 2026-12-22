"""Put one deliberate break into a copy: breaks.py <file> <break>."""
import sys
path, which = sys.argv[1:]
READ = "if enum is None or not _can_hold_enum_codes(array):"
PUT = "if isinstance(value, EnumArray) and _can_hold_enum_codes(array):"
KINDS = 'return array.dtype.kind in "iu"'
BREAKS = {
    "both-checks-off": [(READ, "if enum is None:"), (PUT, "if isinstance(value, EnumArray):")],
    "codes-may-be-bool": [(KINDS, 'return array.dtype.kind in "iub"')],
    "codes-may-be-float": [(KINDS, 'return array.dtype.kind in "iuf"')],
    "codes-may-be-fixed-text": [(KINDS, 'return array.dtype.kind in "iuU"')],
    "codes-may-be-encoded": [(KINDS, 'return array.dtype.kind in "iuV"')],
    "put-excludes-only-encoded": [(PUT, "if isinstance(value, EnumArray) and array.dtype != _OBJECT_JSON:")],
    "str-of-numpy-text": [("str.__str__(item)", "str(item)")],
    "shape-lost": [("numpy.array(items, dtype=object).reshape(shape)", "numpy.array(items, dtype=object)")],
    "text-comes-back-fixed-width": [("return numpy.array(items, dtype=object).reshape(shape)", "return numpy.array(items).reshape(shape)")],
}
text = open(path).read()
for old, new in BREAKS[which]:
    assert text.count(old) == 1, (which, old)
    text = text.replace(old, new)
open(path, "w").write(text)
