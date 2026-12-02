#!/usr/bin/env python3
"""Stand-in for GNU 'time -f "%e %M" -o FILE cmd...' where /usr/bin/time is missing or is BSD time (macOS: no -f/-o).

Writes '<elapsed seconds> <peak RSS in KiB>' to FILE and exits with the command's status. Only the %e and %M
formats are supported, which is all the delta 05/06 scripts use. Elapsed time is monotonic, not wall clock.
"""
import resource, subprocess, sys, time

args = sys.argv[1:]
if len(args) < 5 or args[0] != '-f' or args[2] != '-o':
    sys.exit("usage: portable_time.py -f '%e %M' -o FILE cmd [args...]")
fmt, out, cmd = args[1], args[3], args[4:]
start = time.monotonic()
try:
    code = subprocess.call(cmd)
except FileNotFoundError:
    code = 127
elapsed = time.monotonic() - start
rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // (1024 if sys.platform == 'darwin' else 1)  # bytes on macOS
with open(out, 'w') as f:
    f.write(fmt.replace('%e', f'{elapsed:.2f}').replace('%M', str(rss)) + '\n')
sys.exit(code if code >= 0 else 128 - code)
