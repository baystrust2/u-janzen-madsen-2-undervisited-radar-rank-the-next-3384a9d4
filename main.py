#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON ({"snapshot_date", "games": [...]}) from
/input/<id>.in and writes {"ranked": [...]} (at most 10 eligible game ids,
likeliest first) to /output/<id>.out. A game is eligible when visits < 25,000.
A breakout is an eligible game reaching 100,000 visits within 30 days.

Method (fitted on the 12 public practice snapshots, 68 breakouts):
  * Robust log-linear fit of each game's 14 daily visits (iterative
    outlier removal drops one-day spikes, which fade within days).
    The fit gives a growth rate g and a current level L.
  * Projected 30-day visits: visits + 30 * L * amp(g), where amp assumes
    growth continues for k days then flattens, averaged over k = 10, 12, 14.
  * Hard filters from the practice data: days_since_release > 60 never
    broke out (0 of 68 breakouts, 37% of eligible games); fits with
    residual std > 0.25 are spike noise (0 of 68 breakouts above 0.35).
  * Discounts: brand-new launches (<= 2 days of history) and very young
    games (<= 4 days) are high-variance lottery tickets; games older
    than 30 days fade, so their projection is damped.
  * Quiet-week guard: if no established grower (5+ days of history)
    projects to 100,000 visits, output an empty list -- a quiet week
    (nothing broke out) is passed only by an empty list, and a wrong
    pick there scores 0 anyway.
  * Otherwise pick the games projecting to >= 80,000 visits, strongest
    first, capped at 10 (capped at 5 when few established growers clear
    100,000, so a short list is not diluted past the breakout count).

Pure stdlib, no randomness, no network, no wall-clock reads: two runs
on the same input write byte-identical output. Runs in milliseconds
on the largest snapshots the rules allow (340 games).
"""

import json
import math
import os
import sys

BREAKOUT_VISITS = 100000
ELIGIBLE_VISITS = 25000
MAX_DAYS_SINCE_RELEASE = 60
MAX_FIT_SD = 0.25
EMPTY_BAR = 100000.0
PICK_BAR = 80000.0


def logfit(pts):
    """Least-squares fit of log(visits) = inter + g * day over pts [(x, logy)].

    Returns (g, inter, resid_sd). With fewer than 2 points there is no
    slope to fit, so g = 0 and inter is the single level (or 0).
    """
    if len(pts) < 2:
        return 0.0, (pts[0][1] if pts else 0.0), 0.0
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    g = sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0.0
    inter = my - g * mx
    resid = [p[1] - (inter + g * p[0]) for p in pts]
    sd = math.sqrt(sum(r * r for r in resid) / len(resid)) if resid else 0.0
    return g, inter, sd


def game_features(game):
    """Robust growth features for one game record."""
    daily = list(game.get("daily_visits") or [])
    n = len(daily)
    nonzero = [v for v in daily if v > 0]
    nnz = len(nonzero)
    pts = [(i, math.log(v)) for i, v in enumerate(daily) if v > 0]
    # Iteratively drop one-day spikes (|log residual| > 0.6) and refit:
    # a spike day inflates both the fitted slope and the recent level,
    # yet spike games fade within days and (almost) never break out.
    kept = pts
    for _ in range(3):
        g, inter, sd = logfit(kept)
        if len(kept) <= 3:
            break
        bad = [p for p in kept if abs(p[1] - (inter + g * p[0])) > 0.6]
        if not bad:
            break
        kept = [p for p in kept if abs(p[1] - (inter + g * p[0])) <= 0.6]
    g, inter, sd = logfit(kept)
    level_fit = math.exp(inter + g * (n - 1)) if n else 0.0
    last3 = sorted(nonzero[-3:])
    level_med = last3[len(last3) // 2] if last3 else 0.0
    if nnz >= 5:
        level = 0.6 * level_fit + 0.4 * level_med
    else:
        level = level_med
    return {
        "level": level,
        "g": max(-0.10, min(0.45, g)),
        "sd": sd,
        "nz": nnz,
        "days": int(game.get("days_since_release") or 0),
        "visits": int(game.get("visits") or 0),
    }


def amp_k(g, k):
    """Amplification of the next-30-days sum over 30 * level, if the
    daily level grows at rate g for k more days and then stays flat."""
    if g <= 0.0:
        return 0.7
    if g <= 0.02:
        return 1.0
    grow = (1.0 + g) ** k
    return (((grow - 1.0) / g) + (30 - k) * grow) / 30.0


def projected(feat):
    """Projected visits at snapshot + 30 days, with fitted discounts."""
    if feat["nz"] <= 2:
        amp = 1.5
    else:
        amp = sum(amp_k(feat["g"], k) for k in (10, 12, 14)) / 3.0
    proj = feat["visits"] + 30.0 * feat["level"] * amp
    if feat["nz"] <= 2:
        proj *= 0.5
    if feat["nz"] <= 4:
        proj *= 0.7
    if feat["days"] > 30:
        proj *= 1.0 - 0.5 * (feat["days"] - 30) / 30.0
    return proj


def rank(snapshot):
    games = snapshot.get("games") or []
    scored = []
    for game in games:
        if int(game.get("visits") or 0) >= ELIGIBLE_VISITS:
            continue
        feat = game_features(game)
        if feat["days"] > MAX_DAYS_SINCE_RELEASE:
            continue
        if feat["sd"] > MAX_FIT_SD:
            continue
        scored.append((projected(feat), str(game["id"]), feat["nz"] >= 5))
    if not scored:
        return []
    reliable = [p for p, _gid, rel in scored if rel]
    best_reliable = max(reliable) if reliable else 0.0
    # Quiet-week guard: nothing established projects to a breakout.
    if best_reliable < EMPTY_BAR:
        return []
    n_strong = sum(1 for p in reliable if p >= EMPTY_BAR)
    cap = 5 if n_strong <= 3 else 10
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [gid for proj, gid, _rel in scored if proj >= PICK_BAR][:cap]


def find_case():
    """Return (case_id, input_path). The grader mounts one case under
    /input; the id may also arrive as argv[1] (id or path)."""
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if os.path.isdir(arg):
            ins = sorted(f for f in os.listdir(arg) if f.endswith(".in"))
            if ins:
                return ins[0][:-3], os.path.join(arg, ins[0])
        elif os.path.isfile(arg):
            base = os.path.basename(arg)
            return base[:-3] if base.endswith(".in") else base, arg
        else:
            return arg, os.path.join("/input", arg + ".in")
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    if os.path.isdir(input_dir):
        ins = sorted(f for f in os.listdir(input_dir) if f.endswith(".in"))
        if ins:
            return ins[0][:-3], os.path.join(input_dir, ins[0])
    for cand in (".",):
        ins = sorted(f for f in os.listdir(cand) if f.endswith(".in"))
        if ins:
            return ins[0][:-3], os.path.join(cand, ins[0])
    raise SystemExit("no .in case file found")


def main():
    case_id, in_path = find_case()
    with open(in_path, "r", encoding="utf-8-sig") as fh:
        snapshot = json.load(fh)
    picks = rank(snapshot)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, case_id + ".out")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": picks}) + "\n")


if __name__ == "__main__":
    main()
