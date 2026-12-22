"""kinds.py with no reforms: current law only."""
import sys
import kinds

kinds.REFORMS = {}
kinds.main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:] or kinds.ARMS)
