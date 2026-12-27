"""My named homes with the amounts by hand (law on exchange / as roommates where they differ; `now` is what the change should give)."""
from homes import person as P
NC = dict(status="UNDOCUMENTED", dep=False); COL = dict(NC, college=True); SEC = dict(NC, school=True); CIT = dict(college=True, dep=False)
def U(people, heat=0, elec=0, dw="SINGLE_FAMILY", fuel="NATURAL_GAS", rent=0): return dict(people=people, fuel=fuel, dw=dw, heat=heat, elec=elec, rent=rent)
def H(y, *units, rent=False): return dict(year=y, units=list(units), rent=rent)
B = dict(heat=800, elec=600)
# name, home, by law (text), main by hand (list by unit), now by hand (list by unit)
N = [
 ("host 34,634.99, college student 6,000 with a bill", H(2027, U([P(39, 34634.99)], **B), U([P(20, 6000, **COL)], elec=300)), "200 on exchange, 0 roommate", [200, 0], [200, 0]),
 ("host 34,635.00, college student 6,000 with a bill", H(2027, U([P(39, 34635)], **B), U([P(20, 6000, **COL)], elec=300)), "200 on exchange, 0 roommate", [200, 0], [200, 0]),
 ("host 34,635.01, college student 6,000 with a bill", H(2027, U([P(39, 34635.01)], **B), U([P(20, 6000, **COL)], elec=300)), "0", [0, 0], [0, 0]),
 ("host 25,975.99, school student 10,000 with a bill", H(2027, U([P(39, 25975.99)], **B), U([P(18, 10000, **SEC)], elec=300)), "325 on exchange, 0 roommate", [325, 0], [325, 0]),
 ("host 25,976.00, school student 10,000 with a bill", H(2027, U([P(39, 25976)], **B), U([P(18, 10000, **SEC)], elec=300)), "325 on exchange, 0 roommate", [325, 0], [325, 0]),
 ("host 25,976.01, school student 10,000 with a bill", H(2027, U([P(39, 25976.01)], **B), U([P(18, 10000, **SEC)], elec=300)), "200 on exchange, 0 roommate", [200, 0], [200, 0]),
 ("host 17,316.00, two students in one unit 9,000 with a bill", H(2027, U([P(39, 17316)], **B), U([P(20, 9000, **COL), P(18, **SEC)], elec=300)), "450 on exchange, 200 roommates", [450, 0], [450, 0]),
 ("host 17,316.01, two students in one unit 9,000 with a bill", H(2027, U([P(39, 17316.01)], **B), U([P(20, 9000, **COL), P(18, **SEC)], elec=300)), "325 on exchange, 200 roommates", [325, 0], [325, 0]),
 ("host 32,000, citizen student 6,000 with a bill", H(2027, U([P(39, 32000)], **B), U([P(20, 6000, **CIT)], elec=300)), "200", [200, 125], [200, 0]),
 ("host 32,000, citizen student 13,291.99 with a bill", H(2027, U([P(39, 32000)], **B), U([P(20, 13291.99, **CIT)], elec=300)), "200", [200, 125], [200, 0]),
 ("host 32,000, citizen student 13,292.00 with a bill", H(2027, U([P(39, 32000)], **B), U([P(20, 13292, **CIT)], elec=300)), "200", [200, 125], [200, 0]),
 ("host 32,000, citizen student 13,292.01 with a bill", H(2027, U([P(39, 32000)], **B), U([P(20, 13292.01, **CIT)], elec=300)), "0", [200, 125], [0, 0]),
 ("2025, before the start: host 32,000, citizen student 6,000 with a bill", H(2025, U([P(39, 32000)], **B), U([P(20, 6000, **CIT)], elec=300)), "275 as on main (boarder or roommate unknown)", [175, 100], [175, 100]),
 ("2026, after the start: the same home", H(2026, U([P(39, 32000)], **B), U([P(20, 6000, **CIT)], elec=300)), "200", [200, 125], [200, 0]),
 ("2025: host 32,000, noncitizen college student 6,000 with a bill", H(2025, U([P(39, 32000)], **B), U([P(20, 6000, **COL)], elec=300)), "175 as on main", [175, 0], [175, 0]),
 ("2026: the same home", H(2026, U([P(39, 32000)], **B), U([P(20, 6000, **COL)], elec=300)), "200 on exchange, 0 roommate", [200, 0], [200, 0]),
 ("host 24,300, foster child 2, college student 6,000 with a bill", H(2027, U([P(40, 24300), P(2, foster=True)], **B), U([P(20, 6000, **COL)], elec=300)), "325 on exchange, 200 roommate", [375, 0], [375, 0]),
 ("host 24,300, foster child 2, no student", H(2027, U([P(40, 24300), P(2, foster=True)], **B)), "325", [375], [325]),
 ("retiree 80 with 10,000, daughter 45 with 15,000 of waiver pay, student 16,000", H(2027, U([P(80, ss=10000), P(45, 15000, waiver=15000)], **B), U([P(20, 16000, **COL)], elec=300)), "500 on exchange, 375 roommate", [375, 0], [375, 0]),
 ("the same home without the student", H(2027, U([P(80, ss=10000), P(45, 15000, waiver=15000)], **B)), "500", [375], [500]),
 ("host 36,000, roommate without income, student of 18, 16,000 with a bill", H(2027, U([P(45, 36000)], **B), U([P(30)]), U([P(18, 16000, **COL)], elec=300)), "200 on exchange, 0 roommate", [0, 0, 0], [0, 0, 0]),
 ("the same home, the student is 17", H(2027, U([P(45, 36000)], **B), U([P(30)]), U([P(17, 16000, **COL)], elec=300)), "200", [0, 0, 0], [200, 0, 0]),
 ("host 32,000, student who is a dependent, 25, 6,000", H(2027, U([P(39, 32000)], **B), U([P(25, 6000, **dict(COL, dep=True))], elec=300)), "0", [200, 0], [0, 0]),
 ("host 32,000 single-family, student's unit reports a flat", H(2027, U([P(39, 32000)], **B), U([P(20, 6000, **COL)], elec=300, dw="MULTI_UNIT")), "150 on exchange, 0 roommate", [200, 0], [150, 0]),
 ("student 20 with 6,000 pays the bills, citizen of 17 alone in the other unit", H(2027, U([P(20, 6000, **COL)], **B), U([P(17, dep=False)])), "450", [0, 0], [450, 0]),
 ("student 20 with 6,000 pays the bills, no citizen in the home", H(2027, U([P(20, 6000, **COL)], **B), U([P(35, 9000, **NC)])), "0", [0, 0], [0, 0]),
 ("adult alone with 24,000, must not move", H(2027, U([P(40, 24000)], **B)), "325", [325], [325]),
 ("parent 45,000 and child 3, must not move", H(2027, U([P(35, 45000), P(3)], **B)), "250", [250], [250]),
 ("2026: three retirees 20,500, 12,600 and 22,100 with fuel oil", H(2026, U([P(88, ss=20500)], fuel="FUEL_OIL", **B), U([P(68, ss=12600)], fuel="FUEL_OIL", **B), U([P(74, ss=22100)], fuel="FUEL_OIL", **B)), "0", [500, 625, 500], [0, 0, 0]),
 ("2026: the same with a guest of 51 who earns 8,000", H(2026, U([P(88, ss=20500)], fuel="FUEL_OIL", **B), U([P(68, ss=12600)], fuel="FUEL_OIL", **B), U([P(74, ss=22100)], fuel="FUEL_OIL", **B), U([P(51, 8000)], fuel="FUEL_OIL")), "0 (a guest is not entered)", [500, 625, 500, 0], [500, 625, 500, 0]),
 ("resident 34,600, guest 17,900 entered", H(2027, U([P(39, 34600)], **B), U([P(30, 17900)])), "200 for a guest, 0 roommate", [200, 0], [0, 0]),
 ("resident 36,800, guest 1,700 entered", H(2027, U([P(39, 36800)], **B), U([P(30, 1700)])), "0 for a guest, 200 roommate", [0, 0], [200, 0]),
 ("2020: earners 17,008.96, 6,499.06, 367.98, child 10", H(2020, U([P(35, 17008.96), P(35, 6499.06), P(35, 367.98), P(10)], **B)), "not checked (no manual)", [250], [325]),
 ("2027: three earners with 55,950.00", H(2027, U([P(35, 17008.96), P(35, 26433.06), P(35, 12507.98)], **B)), "200", None, [200]),
]
