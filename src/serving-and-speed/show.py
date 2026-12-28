import json, sys
d = json.load(open(sys.argv[1]))
for r in d:
    if 'avg_ts' not in r:
        print('campi trovati:', list(r.keys())); break
    nome = (r.get('model_filename') or '?').split('/')[-1]
    t = f"pp{r['n_prompt']}" if r.get('n_prompt') else f"tg{r.get('n_gen')}"
    print(f"{nome:42} {str(r.get('backends','')):8} thr={r.get('n_threads')} ngl={r.get('n_gpu_layers')} fa={r.get('flash_attn')} ub={r.get('n_ubatch')} d={r.get('n_depth')} {t:7} {r['avg_ts']:8.2f} ± {r.get('stddev_ts',0):.2f}")
