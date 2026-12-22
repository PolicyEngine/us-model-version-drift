"""Wait, without polling, until the given processes end (at most 580 seconds)."""
import select, sys, time
q, left, end = select.kqueue(), set(), time.time() + 580
for pid in map(int, sys.argv[1:]):
    try:
        q.control([select.kevent(pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_ONESHOT, select.KQ_NOTE_EXIT)], 0)
        left.add(pid)
    except ProcessLookupError:
        pass
while left and time.time() < end:
    for event in q.control(None, 4, max(0, end - time.time())):
        left.discard(event.ident)
print("still running", left)
