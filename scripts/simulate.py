# Simulates all cultures for one seed, saves them, prints a summary and makes plots.
#
#   python scripts/simulate.py            (seed 0)
#   python scripts/simulate.py --seed 3
#
# Saves data/generated/seed<N>/cultures.npz and two plots in figures/.

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER / "src"))
from apres.simulate import load_configs, make_time_points, simulate_all, simulate_culture

COLORS = {"5%": "purple", "2.5%": "green", "1%": "deepskyblue", "0%": "red"}

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int, default=0)
args = parser.parse_args()
sys.stdout.reconfigure(encoding="utf-8")   # the folder name has Chinese characters

base, gen = load_configs()
settings = base["simulation"]

# ---- simulate and save
data = simulate_all(args.seed, base, gen)
out_folder = PROJECT_FOLDER / "data" / "generated" / f"seed{args.seed}"
out_folder.mkdir(parents=True, exist_ok=True)
np.savez_compressed(out_folder / "cultures.npz", **data)
print("saved", out_folder / "cultures.npz")

# ---- summary
t = data["t_h"]
labels = data["labels"]
print("\nshare of time points in each phase:")
for k, name in enumerate(data["class_names"]):
    print(f"  {name}: {np.mean(labels == k):.1%}")

print("\nper serum condition (averages over cultures):")
i96 = np.argmin(np.abs(t - 96))
for k, cond in enumerate(data["condition_names"]):
    pick = data["condition"] == k
    peak_cells = data["X"][pick].max(axis=1).mean()
    min_do = data["signals_clean"][pick, :, 1].min(axis=1).mean()
    ph_96 = data["signals_clean"][pick, i96, 0].mean()
    print(f"  {cond}: peak cells {peak_cells:.3g}/mL, lowest DO {min_do:.1f}%, pH at 96 h {ph_96:.2f}")

max_lactate_g = data["signals_clean"][:, :, 2].max() * settings["lactate_molar_mass_g_per_mol"] / 1000
print(f"\nhighest lactate: {max_lactate_g:.2f} g/L (cap {settings['lactate_cap_g_per_l']} g/L)")
lowest_ph = data["signals_clean"][:, :, 0].min(axis=1)
print(f"lowest pH: {lowest_ph.min():.2f} (median culture {np.median(lowest_ph):.2f})")

# ---- baseline cultures (no randomness) compared with Naciri et al. 2008
print("\nbaseline vs published:")
baseline = {}
for cond, p in gen["conditions"].items():
    baseline[cond] = simulate_culture(p, t, settings["initial_density_cells_per_ml"], gen["solver"])
    ph_96 = np.interp(96, t, baseline[cond]["pH"])
    do_drop = 1 - np.interp(24, t, baseline[cond]["DO"]) / baseline[cond]["DO"][0]
    published = gen["reference_checks"]["pH_at_96h"][cond]
    print(f"  {cond}: pH at 96 h {ph_96:.2f} (published {published}), DO drop by 24 h {do_drop:.0%}")

# ---- plot 1: baseline curves for each serum condition
figures = PROJECT_FOLDER / "figures"
figures.mkdir(exist_ok=True)
fig, ax = plt.subplots(2, 2, figsize=(10, 7), sharex=True)
for cond, out in baseline.items():
    ax[0, 0].plot(t, out["X"] / 1e5, color=COLORS[cond], label=cond)
    ax[0, 1].plot(t, out["DO"], color=COLORS[cond])
    ax[1, 0].plot(t, out["pH"], color=COLORS[cond])
    ax[1, 0].plot(96, gen["reference_checks"]["pH_at_96h"][cond], "o", color=COLORS[cond], mfc="none")
    ax[1, 1].plot(t, out["L"], color=COLORS[cond])
ax[0, 0].set_ylabel("Viable cells (x10^5/mL)")
ax[0, 1].set_ylabel("DO (% air saturation)")
ax[1, 0].set_ylabel("pH (circles = published at 96 h)")
ax[1, 1].set_ylabel("Lactate (mM)")
ax[1, 0].set_xlabel("Time (h)")
ax[1, 1].set_xlabel("Time (h)")
ax[0, 0].legend(title="Serum")
fig.suptitle("Baseline simulation (provisional parameters)")
fig.tight_layout()
fig.savefig(figures / "baseline_by_condition.png", dpi=150)

# ---- plot 2: one noisy culture per condition, background coloured by phase
phase_colors = ["moccasin", "honeydew", "gainsboro"]
fig, ax = plt.subplots(3, 4, figsize=(14, 8), sharex=True)
for col, cond in enumerate(data["condition_names"]):
    i = np.where(data["condition"] == col)[0][0]      # first culture of this condition
    for row, channel in enumerate(data["channel_names"]):
        for k in range(3):
            in_phase = np.where(labels[i] == k)[0]
            if len(in_phase) > 0:
                ax[row, col].axvspan(t[in_phase[0]], t[in_phase[-1]], color=phase_colors[k])
        ax[row, col].plot(t, data["signals"][i, :, row], color="gray", lw=0.6)
        ax[row, col].plot(t, data["signals_clean"][i, :, row], color=COLORS[cond])
        ax[row, 0].set_ylabel(channel)
    ax[0, col].set_title(f"{cond} serum")
    ax[2, col].set_xlabel("Time (h)")
fig.suptitle("Example cultures (grey = with noise). Background: early growth / exponential / stationary")
fig.tight_layout()
fig.savefig(figures / "example_cultures.png", dpi=150)
print("\nplots saved in", figures)
