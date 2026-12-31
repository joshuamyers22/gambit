"""Descriptive trial-order plot; show session drift without claiming independence."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).parent
groups = [[json.loads(p.read_text()) for p in sorted((root / f'qualification/session-{n}').glob('trial-*/trial.json'))]
          for n in range(1,5)]
assert [len(g) for g in groups] == [50]*4
fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True, constrained_layout=True)
colors = ['#2563eb','#059669','#d97706','#7c3aed']
for ax, name, label, divisor in zip(axes,
        ['execution_seconds','harness_seconds','peak_rss_bytes'],
        ['Prepared-chunk execution (s)','Full harness (s)','Peak RSS (MiB)'],[1,1,1024**2]):
    for session, (group,color) in enumerate(zip(groups,colors)):
        x = list(range(50*session+1,50*session+51))
        y = [row['measurement'][name]/divisor for row in group]
        ax.plot(x,y,'.-',markersize=3,linewidth=.7,color=color,label=f'Session {session+1}')
    for boundary in (50.5,100.5,150.5):
        ax.axvline(boundary,color='#94a3b8',linestyle='--',linewidth=.8)
    ax.set_ylabel(label)
    ax.grid(axis='y',alpha=.25)
    ax.spines[['top','right']].set_visible(False)
axes[0].legend(ncol=4,loc='upper center',fontsize=9)
axes[-1].set_xlabel('Trial order (exactly 50 trials per session; quiet intervals omitted from x-axis)')
fig.suptitle('4e3282a: 200 successful trials; numerical limits met\nFull-harness serial dependence leaves statistical qualification inconclusive',fontsize=13)
fig.savefig(root/'trial-order.png',dpi=170)
fig.savefig(root/'trial-order.svg')
