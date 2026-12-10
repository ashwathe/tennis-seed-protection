"""Rulebook draw placement, exact bracket probabilities, and bootstrap summaries."""

import numpy as np
import pandas as pd

from .constants import GROUPS, SEED_POSITIONS_128


def draws(order, fmt, M, rng):
    """Return M draws using the rulebook's 128-player seed-position table.

    ``order`` contains player indices sorted by pre-tournament world ranking.
    These are hypothetical draws for a fixed entrant field, not reconstructions
    of historical withdrawals, replacement positions, or Wimbledon seed formulas.
    """
    out = np.empty((M, 128), int)
    nseed = {"none": 0, "16": 16, "32": 32}[fmt]
    for m in range(M):
        br = np.full(128, -1)
        if nseed:
            br[0] = order[0]
            br[127] = order[1]
            for (first, last), positions in SEED_POSITIONS_128.items():
                if first > nseed:
                    break
                # Convert the source's one-based lines only at array assignment.
                slots = np.asarray(positions) - 1
                br[slots] = rng.permutation(order[first - 1 : last])
        free = np.where(br < 0)[0]
        br[free] = rng.permutation(order[nseed:])
        out[m] = br
    return out


def solve(P, br):
    """exact reach probabilities for each bracket; returns M x 8 x 128 (by position)"""
    M = len(br)
    Q = P[br[:, :, None], br[:, None, :]]
    v = np.ones((M, 128))
    res = [v]
    for r in range(7):
        h = 2**r
        b = v.reshape(M, -1, 2, h)
        new = np.empty_like(b)
        for k in range(b.shape[1]):
            a = slice(2 * h * k, 2 * h * k + h)
            c = slice(2 * h * k + h, 2 * h * k + 2 * h)
            new[:, k, 0] = b[:, k, 0] * np.einsum("mij,mj->mi", Q[:, a, c], b[:, k, 1])
            new[:, k, 1] = b[:, k, 1] * np.einsum("mij,mj->mi", Q[:, c, a], b[:, k, 0])
        v = new.reshape(M, 128)
        res.append(v)
    return np.stack(res, 1)


def run_simulations(g, betas, tour, probability_tables=None):
    """Compare seeded and unseeded draws with the original seeds and trial counts."""
    o = {}
    for name in ("Rank + Elo + surface Elo", "Rank only"):
        c, b = betas[name]
        ev = []
        rng = np.random.default_rng(1)
        M = 10000 if len(c) == 3 else 2000
        for (yr, s), e in g[g.year >= 2019].groupby(["year", "slam"]):
            pl = {}
            for r in e.itertuples():
                pl[r.winner_id] = (r.winner_rank, r.we, r.wse)
                pl[r.loser_id] = (r.loser_rank, r._asdict()["le"], r.lse)
            A = np.array([pl[k] for k in pl], float)
            assert len(A) == 128
            A[:, 0] = np.where(np.isnan(A[:, 0]), 1500, A[:, 0])
            Z = np.c_[-np.log(A[:, 0]), A[:, 1] / 400, A[:, 2] / 400][:, c]
            z = Z @ b
            P = 1 / (1 + np.exp(-(z[:, None] - z[None, :])))
            order = np.argsort(A[:, 0], kind="stable")
            rank_of = np.empty(128, int)
            rank_of[order] = np.arange(128)
            res = {}
            for fmt in ("32", "16", "none"):
                acc = np.zeros((8, 128))
                for _ in range(M // 500):
                    br = draws(order, fmt, 500, rng)
                    V = solve(P, br)
                    for lv in range(8):
                        acc[lv] += np.bincount(
                            br.ravel(), weights=V[:, lv].ravel(), minlength=128
                        )
                acc /= M
                assert abs(acc[7].sum() - 1) < 1e-9
                res[fmt] = acc[:, order]  # by ranking position
                if probability_tables is not None:
                    names = dict(zip(e.winner_id, e.winner_name))
                    names.update(zip(e.loser_id, e.loser_name))
                    ids = np.asarray(list(pl))[order]
                    event = e.iloc[0]
                    table = pd.DataFrame(
                        {
                            "tournament_id": event.tourney_id,
                            "tournament": s,
                            "tournament_date": int(event.tourney_date),
                            "year": int(yr),
                            "surface": event.surface,
                            "player_id": ids,
                            "player_name": [names[pid] for pid in ids],
                            "entrant_rank": np.arange(1, 129),
                            "ranking_group": np.repeat(GROUPS, [2, 2, 4, 8, 16, 96]),
                            "model": name,
                            "draw_format": fmt,
                            "sampled_brackets": M,
                        }
                    )
                    for lv, column in enumerate(
                        [
                            "reach_r64",
                            "reach_r32",
                            "reach_r16",
                            "reach_qf",
                            "reach_sf",
                            "reach_f",
                            "win_title",
                        ],
                        start=1,
                    ):
                        table[column] = acc[lv, order]
                    probability_tables.append(table)
            ev.append(res)
        key = "sim" if len(c) == 3 else "sim_rankonly"
        S = {
            f: np.stack([e[f] for e in ev]) for f in ("32", "16", "none")
        }  # events x 8 x 128
        o["n_sim_events"] = len(ev)
        slots = [
            range(0, 2),
            range(2, 4),
            range(4, 8),
            range(8, 16),
            range(16, 32),
            range(32, 128),
        ]
        boot = np.random.default_rng(3).integers(0, len(ev), (5000, len(ev)))
        o[key] = {}
        for k, sl in enumerate(slots):
            q = {}
            for lvname, lv in (("W", 7), ("QF", 4), ("R16", 3), ("R32", 2)):
                per = {f: 100 * S[f][:, lv][:, list(sl)].mean(1) for f in S}
                q[lvname] = {f: round(float(v.mean()), 3) for f, v in per.items()}
                for a, bb in (("32", "none"), ("32", "16"), ("16", "none")):
                    diff = per[a] - per[bb]
                    bs = diff[boot].mean(1)
                    q[lvname][f"{a}-{bb}"] = [
                        round(float(diff.mean()), 3),
                        round(float(np.percentile(bs, 2.5)), 3),
                        round(float(np.percentile(bs, 97.5)), 3),
                    ]
            o[key][GROUPS[k]] = q
        print(tour, key, "done", flush=True)
    return o
