# Splits one seed's cultures into train / val / test (run simulate.py first).
#
#   python scripts/make_split.py            (seed 0)
#   python scripts/make_split.py --seed 3
#
# Saves split.json (which cultures go where) and split_summary.csv
# in data/generated/seed<N>/.

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER / "src"))
from apres.simulate import load_configs
from apres.split import split_cultures

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int, default=0)
args = parser.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

base, gen = load_configs()
folder = PROJECT_FOLDER / "data" / "generated" / f"seed{args.seed}"
data = np.load(folder / "cultures.npz")

split = split_cultures(data["condition"], base["split"]["counts"], args.seed)

with open(folder / "split.json", "w") as f:
    json.dump(split, f, indent=1)

# summary table: how many cultures of each condition, and share of each phase
rows = []
for name, cultures in split.items():
    row = {"split": name, "cultures": len(cultures)}
    for k, cond in enumerate(data["condition_names"]):
        row[f"cultures_{cond}"] = int(np.sum(data["condition"][cultures] == k))
    for k, phase in enumerate(data["class_names"]):
        row[f"share_{phase}"] = round(float(np.mean(data["labels"][cultures] == k)), 4)
    rows.append(row)
    print(row)

with open(folder / "split_summary.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("saved split.json and split_summary.csv in", folder)
