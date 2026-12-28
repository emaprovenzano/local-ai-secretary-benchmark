#!/usr/bin/env python3
"""Tempi di risposta per domanda dai risultati v2 (campo seconds, timings_turns).
Uso: python3 scripts/tempi.py [--rep N]   (default: tutte le ripetizioni)"""
import argparse, collections, glob, json, os, statistics as st

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results', 'v2')

def q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))]

ap = argparse.ArgumentParser()
ap.add_argument('--rep', type=int)
a = ap.parse_args()
rows = collections.defaultdict(list)
for f in sorted(glob.glob(D + '/*.r[0-9].jsonl')):
    m, rep = os.path.basename(f)[:-6].rsplit('.', 1)
    if a.rep is not None and rep != f'r{a.rep}':
        continue
    for l in open(f):
        d = json.loads(l)
        tt = d.get('timings_turns') or [d.get('timings') or {}]
        pr = sum(t.get('prompt_ms', 0) for t in tt) / 1000
        ge = sum(t.get('predicted_ms', 0) for t in tt) / 1000
        rows[m].append((d['seconds'], pr, ge, d['kind'], d['ok'], d['usage'].get('completion_tokens', 0)))
kinds = sorted({r[3] for v in rows.values() for r in v})
print('| Modello | n | OK | Media s | Mediana s | p90 s | Max s | % lettura prompt | Token out (mediana) | ≤30 s | ≤60 s | ' + ' | '.join(f'{k} (med. s)' for k in kinds) + ' |')
print('|' + '---|' * (11 + len(kinds)))
for m, r in sorted(rows.items(), key=lambda x: st.median([a[0] for a in x[1]])):
    s = [x[0] for x in r]
    pr = sum(x[1] for x in r); ge = sum(x[2] for x in r)
    bk = collections.defaultdict(list)
    for x in r:
        bk[x[3]].append(x[0])
    print(f'| {m} | {len(s)} | {sum(x[4] for x in r)} | {st.mean(s):.0f} | {st.median(s):.0f} | {q(s, .9):.0f} | {max(s):.0f} | '
          f'{100 * pr / (pr + ge):.0f}% | {st.median([x[5] for x in r]):.0f} | {100 * sum(x <= 30 for x in s) / len(s):.0f}% | '
          f'{100 * sum(x <= 60 for x in s) / len(s):.0f}% | ' + ' | '.join(f'{st.median(bk[k]):.0f}' if bk[k] else '–' for k in kinds) + ' |')
