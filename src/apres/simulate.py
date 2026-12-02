# Simulates cell cultures: pH, dissolved oxygen (DO) and lactate over 168 h,
# plus the growth-phase label at every time point.
#
# Variables:
#   X = viable cells (cells/mL)
#   S = glucose (mM)
#   L = lactate (mM)
#   C = dissolved oxygen (fraction of air saturation, 1.0 = 100%)
#
# Equations:
#   dX/dt = mu_max * lag(t) * S/(K_S+S) * X  -  k_d * K_D/(K_D+S) * X
#   lag(t) = 1 / (1 + exp(-(t - t_lag)/tau))
#   dS/dt = -q_S * S/(K_S+S) * X
#   dL/dt = Y_LS * q_S * S/(K_S+S) * X  -  q_L * [S < S_shift] * L/(K_L+L) * X
#   dC/dt = kLa * (C_star - C)  -  q_O2 * C/(K_O+C) * X
#   pH = pH0 - (L - L0)/beta
#   DO (%) = 100 * C
#
# Note: C/(K_O+C) is my addition to the original equations. It slows oxygen
# use as oxygen runs out, so DO can't go below zero.

from pathlib import Path

import numpy as np
import yaml
from scipy.integrate import solve_ivp

PROJECT_FOLDER = Path(__file__).resolve().parents[2]
CHANNELS = ["pH", "DO", "lactate"]
CLASSES = ["early_growth", "exponential", "stationary_death"]


def load_configs():
    with open(PROJECT_FOLDER / "configs" / "base.yaml", encoding="utf-8") as f:
        base = yaml.safe_load(f)
    with open(PROJECT_FOLDER / "configs" / "generator.yaml", encoding="utf-8") as f:
        gen = yaml.safe_load(f)
    return base, gen


def make_time_points(base):
    # every 10 minutes for 168 hours -> 1008 points (in hours)
    settings = base["simulation"]
    n_points = int(settings["duration_h"] * 60 / settings["sample_interval_min"])
    return np.arange(n_points) * settings["sample_interval_min"] / 60


def growth_rate(t, S, p):
    # net growth rate mu_net = (1/X) dX/dt
    S = np.maximum(S, 0)
    lag = 1 / (1 + np.exp(-(t - p["t_lag"]) / p["tau"]))
    growth = p["mu_max"] * lag * S / (p["K_S"] + S)
    death = p["k_d"] * p["K_D"] / (p["K_D"] + S)   # death speeds up when glucose runs low
    return growth - death


def model(t, y, p):
    X, S, L, C = y
    S = max(S, 0)
    L = max(L, 0)
    C = max(C, 0)

    dX = growth_rate(t, S, p) * X

    glucose_used = p["q_S"] * S / (p["K_S"] + S) * X
    dS = -glucose_used

    # cells start eating lactate once glucose drops below S_shift
    if S < p["S_shift"]:
        lactate_eaten = p["q_L"] * L / (p["K_L"] + L) * X
    else:
        lactate_eaten = 0
    dL = p["Y_LS"] * glucose_used - lactate_eaten

    # oxygen comes in from the air (kLa term) and cells use it up
    dC = p["kLa"] * (p["C_star"] - C) - p["q_O2"] * C / (p["K_O"] + C) * X

    return [dX, dS, dL, dC]


def simulate_culture(p, t, x0, solver):
    start = [x0, p["S0"], p["L0"], p["C0"]]
    sol = solve_ivp(model, (t[0], t[-1]), start, t_eval=t, args=(p,),
                    method=solver["method"], rtol=solver["rtol"], atol=solver["atol"])
    if not sol.success:
        raise RuntimeError("ODE solver failed: " + sol.message)
    X, S, L, C = sol.y

    result = {
        "X": X,
        "S": S,
        "L": L,
        "pH": p["pH0"] - (L - p["L0"]) / p["beta"],
        "DO": 100 * C,
        "mu_net": growth_rate(t, S, p),
    }
    return result


def make_labels(mu_net, low, high):
    # 0 = early growth, 1 = exponential, 2 = stationary/death
    # (my reading of the 0.3/0.7 thresholds - still to confirm with Table 3)
    #   early growth: from the start until mu_net first reaches high * max
    #   exponential:  from there until mu_net first drops below low * max
    #   stationary/death: everything after that
    labels = np.full(len(mu_net), 2)
    peak = mu_net.max()
    if peak <= 0:          # culture never grows
        return labels

    exp_start = np.argmax(mu_net >= high * peak)
    stat_start = len(mu_net)
    for i in range(exp_start, len(mu_net)):
        if mu_net[i] < low * peak:
            stat_start = i
            break

    labels[:exp_start] = 0
    labels[exp_start:stat_start] = 1
    return labels


def random_params(baseline, names_to_vary, cv, cv_overrides, rng):
    # each culture gets its own parameters: baseline * random log-normal factor
    # (the factor averages 1, with the chosen coefficient of variation)
    p = dict(baseline)
    for name in names_to_vary:
        this_cv = cv_overrides.get(name, cv)
        sigma = np.sqrt(np.log(1 + this_cv**2))
        p[name] = baseline[name] * rng.lognormal(mean=-sigma**2 / 2, sigma=sigma)
    return p


def add_noise_and_drift(signals, t, noise_sd, drift_factor, rng):
    # signals: one row per time point, one column per channel
    noise = rng.normal(0, noise_sd, size=signals.shape)

    # linear drift: average size of the drift at the end = drift_factor * noise SD
    # (for a normal variable, mean of |d| = sd * sqrt(2/pi), so scale by sqrt(pi/2))
    drift_at_end = rng.normal(0, drift_factor * noise_sd * np.sqrt(np.pi / 2))
    drift = np.outer(t / t[-1], drift_at_end)

    return signals + noise + drift


def simulate_all(seed, base, gen):
    settings = base["simulation"]
    rng = np.random.default_rng(seed)
    t = make_time_points(base)
    noise_sd = np.array([settings["noise_sd"][c] for c in CHANNELS])
    cv = settings["variability"]["cv"]
    cv_overrides = settings["variability"].get("cv_overrides", {})
    low = base["classes"]["thresholds"]["low"]
    high = base["classes"]["thresholds"]["high"]

    noisy, clean, cells, labels, condition, params = [], [], [], [], [], []

    for cond_number, cond in enumerate(settings["serum_conditions"]):
        for _ in range(settings["cultures_per_condition"]):
            p = random_params(gen["conditions"][cond], gen["varied_parameters"], cv, cv_overrides, rng)
            out = simulate_culture(p, t, settings["initial_density_cells_per_ml"], gen["solver"])

            signals = np.column_stack([out["pH"], out["DO"], out["L"]])
            clean.append(signals)
            noisy.append(add_noise_and_drift(
                signals, t, noise_sd, settings["drift"]["expected_abs_drift_over_run_x_noise_sd"], rng))
            cells.append(out["X"])
            labels.append(make_labels(out["mu_net"], low, high))
            condition.append(cond_number)
            params.append([p[name] for name in gen["varied_parameters"]])

    return {
        "t_h": t,
        "signals": np.array(noisy, dtype=np.float32),        # what the models will see
        "signals_clean": np.array(clean, dtype=np.float32),
        "X": np.array(cells, dtype=np.float32),              # hidden from the models
        "labels": np.array(labels, dtype=np.int8),
        "condition": np.array(condition, dtype=np.int8),
        "params": np.array(params),
        "param_names": np.array(gen["varied_parameters"]),
        "condition_names": np.array(settings["serum_conditions"]),
        "channel_names": np.array(CHANNELS),
        "class_names": np.array(CLASSES),
        "seed": np.array(seed),
    }
