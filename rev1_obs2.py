import csv
from collections import defaultdict

rows = []
with open('runs/summary.csv') as f:
    reader = csv.DictReader(f)
    for r in reader:
        if r['status'] == 'ok':
            rows.append(r)

# Agrupar por (llm, schema, db)
groups = defaultdict(dict)
for r in rows:
    key = (r['llm'], r['schema'], r['db'])
    groups[key][r['mode']] = r

# Subconjunto emparejado: combinaciones con los 3 modos
matched = {k: v for k, v in groups.items() if len(v) == 3}
print(f"Combinaciones totales: {len(groups)}")
print(f"Combinaciones emparejadas (3 modos): {len(matched)}")
print(f"Combinaciones NO emparejadas: {len(groups) - len(matched)}")

# Medias por modo sobre el subconjunto emparejado
for mode in ['llm_only', 'rag', 'rag_validation']:
    ta_vals = [float(v[mode]['table_acc']) for v in matched.values()]
    fk_vals = [float(v[mode]['fk_acc']) for v in matched.values() if v[mode]['fk_acc']]
    print(f"{mode}: TA={sum(ta_vals)/len(ta_vals):.4f}, FK={sum(fk_vals)/len(fk_vals):.4f}, N={len(ta_vals)}")