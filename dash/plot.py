import sys
import pandas as pd
import matplotlib.pyplot as plt

run = sys.argv[1]                      # e.g. results/abrDynamic_run1
p = pd.read_csv(f'{run}/player_log.csv')
b = pd.read_csv(f'{run}/bw_log.csv', names=['t', 'cap_kbps'])

t0 = b.t.iloc[0]
p['t'] -= t0
b['t'] -= t0

fig, ax = plt.subplots(2, 1, sharex=True, figsize=(10, 6))

ax[0].step(b.t, b.cap_kbps, where='post', label='tc bandwidth cap')
ax[0].step(p.t, p.bitrate_kbps, where='post', label='bitrate chosen by player')
ax[0].set_ylabel('kbps')
ax[0].legend()
ax[0].set_title(run)

ax[1].plot(p.t, p.buffer_s)
for t in p[p.event == 'stall'].t:
    ax[1].axvline(t, color='r', alpha=.5)
ax[1].set_ylabel('buffer (s)')
ax[1].set_xlabel('time (s)')

plt.tight_layout()
plt.savefig(f'{run}/plot.png', dpi=150)
print('saved', f'{run}/plot.png')
