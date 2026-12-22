# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Writes example/out/main.json, the delink spec of main.obj, from the example's linker map (the answer key).

In a real project there is no map: you work these numbers out (GUIDE_BY_HAND.md, step 10). usage: python3 -I example/make_spec.py"""
import json, os, re
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'); t = open(out + '/answer/target.map', errors='replace').read()
base = {n: int(a, 16) for n, a in re.findall(r'^ (\d{4}):([0-9A-F]{8}) [0-9A-F]+H _(?:TEXT|DATA|BSS)\b', t, re.M)}
segs = [{'name': s, 'class': c, 'start': hex(base[n] + int(o, 16)), 'length': int(ln, 16)}
        for n, o, ln, c, s in re.findall(r'^ (\d{4}):([0-9A-F]{8}) ([0-9A-F]{8}) C=(\w+) +S=(\w+) .*MAIN\.OBJ', t, re.M) if int(ln, 16)]
syms = {name: hex(base[n] + int(o, 16)) for n, o, name in re.findall(r'^ (\d{4}):([0-9A-F]{8}) +(\S+)$', t, re.M) if n in base}
need = ['@boxArea$qpx3Box', '@clampTo$qiii', '@sumPositive$qpxii', '@average$qpxfi', '@sizeName$qi', '_gCalls', '_printf']
spec = {'name': 'main.cpp', 'segments': segs, 'externals': {k: syms[k] for k in need}, 'publics': {'_main': syms['_main']}}
json.dump(spec, open(out + '/main.json', 'w'), indent=1); print(json.dumps(spec, indent=1))
