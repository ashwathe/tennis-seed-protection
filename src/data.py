"""Read local annual match CSVs without downloading or modifying them."""

import glob

import pandas as pd


def load(root, t):
    fs = sorted(glob.glob(f"{root}/{t}/{t}_matches_[12]*.csv"))
    d = pd.concat([pd.read_csv(f, low_memory=False) for f in fs], ignore_index=True)
    d["year"] = d.tourney_date // 10000
    return d.sort_values(
        ["tourney_date", "tourney_id", "match_num"], kind="stable"
    ).reset_index(drop=True)


def grand_slam_matches(d):
    """Select the same Grand Slam records as the original script."""
    from .constants import RO, SLAMS

    g = d[
        (d.tourney_level == "G")
        & d.tourney_name.str.lower().isin([s.lower() for s in SLAMS])
        & d["round"].isin(RO)
    ].copy()
    g["slam"] = g.tourney_name.replace({"Us Open": "US Open"})
    return g
