"""Historical seed-group summaries and before/after era comparisons."""

import numpy as np
import pandas as pd

from .constants import HIST_GROUPS, RO, STUDY_END_YEAR


def grp(s):
    if pd.isna(s):
        return 6
    return (
        0
        if s <= 2
        else 1 if s <= 4 else 2 if s <= 8 else 3 if s <= 16 else 4 if s <= 32 else 5
    )


def historical_seed_performance(g):
    """Summarize advancement using the original actual-seed grouping."""
    o = {}
    rows = []
    for (y, s), e in g[(g.year >= 2002)].groupby(["year", "slam"]):
        pl = {}
        for r in e.itertuples():
            for pid, seed, won in (
                (r.winner_id, r.winner_seed, 1),
                (r.loser_id, r.loser_seed, 0),
            ):
                sd = pd.to_numeric(seed, errors="coerce")
                reach = RO[r.round] + won
                p = pl.setdefault(pid, [np.nan, 0])
                if sd == sd:
                    p[0] = sd
                p[1] = max(p[1], reach)
        rows += [(y, s, grp(sd), rc) for sd, rc in pl.values()]
    h = pd.DataFrame(rows, columns=["y", "s", "g", "reach"])
    o["n_events"] = int(h.groupby(["y", "s"]).ngroups)
    o["hist"] = {
        HIST_GROUPS[k]: {
            "n": len(x),
            **{
                nm: round(100 * (x.reach >= lv).mean(), 2)
                for nm, lv in (
                    ("R32", 2),
                    ("R16", 3),
                    ("QF", 4),
                    ("SF", 5),
                    ("F", 6),
                    ("W", 7),
                )
            },
            "titles": int((x.reach == 7).sum()),
        }
        for k, x in h.groupby("g")
    }
    return o


def compare_eras(g):
    """Compare third-round appearances for entrants ranked 17 through 32."""

    def era(a, b_):
        v = []
        for _, e in g[(g.year >= a) & (g.year <= b_)].groupby(["year", "slam"]):
            rk = {}
            rc = {}
            for r in e.itertuples():
                for pid, k, won in (
                    (r.winner_id, r.winner_rank, 1),
                    (r.loser_id, r.loser_rank, 0),
                ):
                    rk[pid] = k if k == k else 1500
                    rc[pid] = max(rc.get(pid, 0), RO[r.round] + won)
            order = sorted(rk, key=rk.get)
            v += [rc[p] >= 2 for p in order[16:32]]
        return {"n": len(v), "R32": round(100 * float(np.mean(v)), 1)}

    return {
        "1990-2000": era(1990, 2000),
        f"2002-{STUDY_END_YEAR}": era(2002, STUDY_END_YEAR),
    }
