#!/usr/bin/env python3
"""Prova di contesa sulla banda di memoria (MISURA-RAM.md, punto 4): velocità di generazione (tg) e di lettura del prompt (pp)
di llama-server con 0, K1 e K2 processi "affamati" di memoria sulla stessa macchina. Stress SINTETICO (copie di buffer da 128 MiB,
fuori dalla cache della CPU), non il carico reale dello stack: dà un ordine di grandezza del rallentamento, non una previsione.
Il server va avviato a parte (serve.sh) e fermato a parte. Uso: prova_banda.py [--url URL] [--hogs 0,3,8] [--trials 3]"""
import argparse, json, os, signal, subprocess, sys, time, urllib.request, statistics

HOG = "import sys\na = bytearray(128 << 20)\nwhile True:\n    b = bytes(a)\n    a[:1] = b[:1]\n"
SHORT = "Elenca in una lista numerata 80 pianeti, lune e asteroidi del sistema solare, con una frase ciascuno."
LONG = ("Riga di log di prova numero {i}: il servizio ha risposto in {ms} ms con codice 200.\n")

def post(url, p):
    r = urllib.request.Request(url + "/v1/chat/completions", json.dumps(p).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=900) as f:
        return json.load(f)

def probe(url, long):
    txt = SHORT if not long else "".join(LONG.format(i=i, ms=(i * 7) % 900) for i in range(150)) + "\nQuante righe ci sono? Rispondi con un numero."
    d = post(url, {"messages": [{"role": "user", "content": txt}], "temperature": 0, "seed": 1, "max_tokens": 200 if not long else 8,
                   "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}})
    t = d["timings"]
    return t["predicted_per_second"], t["prompt_per_second"], t["prompt_n"], t["predicted_n"]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--hogs", default="0,3,8"); ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--out", default="")
    a = ap.parse_args(); out = []
    print(f"{'hog':>4} {'tg t/s (mediana)':>17} {'tg prove':>26} {'pp t/s (mediana)':>17} {'pp prove':>26}")
    for k in [int(x) for x in a.hogs.split(",")]:
        procs = []
        try:
            for _ in range(k):
                procs.append(subprocess.Popen([sys.executable, "-c", HOG], start_new_session=True))
            time.sleep(5 if k else 0)
            tg = [probe(a.url, False)[0] for _ in range(a.trials)]
            pp = [probe(a.url, True)[1] for _ in range(a.trials)]
        finally:
            for p in procs:
                try: os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError: pass
            for p in procs: p.wait()
        row = {"hogs": k, "tg_median": statistics.median(tg), "tg": tg, "pp_median": statistics.median(pp), "pp": pp}
        out.append(row)
        print(f"{k:>4} {row['tg_median']:>17.2f} {str([round(x,1) for x in tg]):>26} {row['pp_median']:>17.1f} {str([round(x) for x in pp]):>26}", flush=True)
    base = out[0]
    for r in out[1:]:
        print(f"con {r['hogs']} processi: tg {100*(r['tg_median']/base['tg_median']-1):+.1f}%  pp {100*(r['pp_median']/base['pp_median']-1):+.1f}%")
    if a.out:
        with open(a.out, "w") as f: json.dump(out, f, indent=1)
        print("scritto", a.out)

if __name__ == "__main__":
    main()
