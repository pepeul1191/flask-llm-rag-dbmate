import pandas as pd, numpy as np
from scipy import stats

df = pd.read_csv('docs/summary.csv')
ok = df[df['status'] == 'ok']

def ci(d):
    n = len(d); m = d.mean(); sd = d.std(ddof=1)
    h = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n)
    return m, sd, m - h, m + h, n

for mode, g in ok.groupby('mode'):
    m, sd, lo, hi, n = ci(g.table_acc)
    print(f"{mode}: n={n}, TA={m:.4f}±{sd:.4f} [{lo:.4f},{hi:.4f}]")

key = ['llm', 'schema', 'db']
rag = ok[ok['mode'] == 'rag'].set_index(key)
rv = ok[ok['mode'] == 'rag_validation'].set_index(key)
common = rag.index.intersection(rv.index)
d = (rv.loc[common, 'table_acc'] - rag.loc[common, 'table_acc']).dropna()
print(f"Paired n={len(d)}, diff={d.mean():+.4f}, "
      f"CI={ci(d)[2:4]}, p={stats.wilcoxon(d).pvalue:.4f}")