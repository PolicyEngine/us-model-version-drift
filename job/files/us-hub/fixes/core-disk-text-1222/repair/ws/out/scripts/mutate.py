"""Put one deliberate break into a copy: mutate.py <file> <break>."""
import sys
path, which = sys.argv[1:]
BREAKS = {
    "decode-ignores-content": ("if enum is not None and _can_hold_enum_codes(array):", "if enum is not None:"),
    "put-records-text-as-enum": ("if isinstance(value, EnumArray) and _can_hold_enum_codes(array):", "if isinstance(value, EnumArray):"),
    "numpy-text-item": ("items.append(str.__str__(item))", "items.append(item.item())"),
    "enum-never-attached": ('return array.dtype.kind in "iu"', "return False"),
}
old, new = BREAKS[which]
text = open(path).read()
assert text.count(old) == 1, which
open(path, "w").write(text.replace(old, new))
