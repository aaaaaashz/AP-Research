# Splits cultures into train / validation / test.
# A whole culture always goes into one split, so the models are tested on
# cultures they never saw while training. Each serum condition is split
# separately so every split has the same mix of conditions.

import numpy as np


def split_cultures(condition, counts, seed):
    # condition: serum condition number of each culture, e.g. [0,0,...,3,3]
    # counts: e.g. {"train": 168, "val": 36, "test": 36}

    # separate random numbers from the simulation, but still set by the same seed
    rng = np.random.default_rng([seed, 1])

    n_conditions = len(np.unique(condition))
    per_condition = {name: n // n_conditions for name, n in counts.items()}   # 42 / 9 / 9

    split = {"train": [], "val": [], "test": []}
    for c in np.unique(condition):
        cultures = rng.permutation(np.where(condition == c)[0])   # shuffle this condition's cultures
        n_train = per_condition["train"]
        n_val = per_condition["val"]
        split["train"] += list(cultures[:n_train])
        split["val"] += list(cultures[n_train:n_train + n_val])
        split["test"] += list(cultures[n_train + n_val:])

    # check: every culture is used exactly once
    everything = split["train"] + split["val"] + split["test"]
    assert sorted(everything) == list(range(len(condition))), "split is missing or repeating cultures"
    for name, n in counts.items():
        assert len(split[name]) == n, f"{name} has {len(split[name])} cultures, expected {n}"

    return {name: sorted(int(i) for i in idx) for name, idx in split.items()}
