"""Pre-tournament Elo ratings and the original logistic probability models."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def eligible_matches(d, include_incomplete=False):
    """Select playing-strength observations without deleting advancement records."""
    scores = d.score.fillna("").astype(str).str.upper()
    valid = d.winner_id.ne(d.loser_id) & ~scores.str.contains("W/O", regex=False)
    if not include_incomplete:
        valid &= ~scores.str.contains(r"\b(?:RET|DEF)\b", regex=True)
    return valid


def elo(d, include_incomplete=False):
    """pre-tournament overall and surface Elo, K = 250/(n+5)^0.4"""
    R, S, n, ns = {}, {}, {}, {}
    out = np.zeros((len(d), 4))
    cols = d[["winner_id", "loser_id", "surface", "score"]].to_numpy(object)
    valid = eligible_matches(d, include_incomplete).to_numpy()
    for _, idx in d.groupby(["tourney_date", "tourney_id"], sort=True).indices.items():
        for i in idx:
            w, l, s, _sc = cols[i]
            out[i] = [
                R.get(w, 1500),
                R.get(l, 1500),
                S.get((w, s), 1500),
                S.get((l, s), 1500),
            ]
        for i in idx:
            w, l, s, sc = cols[i]
            if not valid[i]:
                continue
            updates = [(R, n, w, l)]
            if s in ("Hard", "Clay", "Grass", "Carpet"):
                updates.append((S, ns, (w, s), (l, s)))
            for D, N, a, b in updates:
                ra, rb = D.get(a, 1500), D.get(b, 1500)
                e = 1 / (1 + 10 ** ((rb - ra) / 400))
                D[a] = ra + 250 / (N.get(a, 0) + 5) ** 0.4 * (1 - e)
                D[b] = rb - 250 / (N.get(b, 0) + 5) ** 0.4 * (1 - e)
                N[a] = N.get(a, 0) + 1
                N[b] = N.get(b, 0) + 1
    for j, c in enumerate(["we", "le", "wse", "lse"]):
        d[c] = out[:, j]


def fit(X, y):
    f = lambda b: (
        np.sum(np.logaddexp(0, X @ b) - y * (X @ b)),
        X.T @ (1 / (1 + np.exp(-X @ b)) - y),
    )
    return minimize(f, np.zeros(X.shape[1]), jac=True, method="BFGS").x


def train_and_evaluate_models(g, include_incomplete=False, prediction_tables=None):
    """Fit through 2018 and evaluate on later matches; return results and coefficients."""
    o = {}
    m = g[eligible_matches(g, include_incomplete) & (g.year >= 2002)].copy()
    rng = np.random.default_rng(7)
    flip = rng.random(len(m)) < 0.5
    sg = np.where(flip, -1, 1)
    y = (~flip).astype(float)
    wr = m.winner_rank.fillna(1500)
    lr = m.loser_rank.fillna(1500)
    F = (
        np.c_[np.log(lr) - np.log(wr), (m["we"] - m["le"]) / 400, (m.wse - m.lse) / 400]
        * sg[:, None]
    )
    tr = (m.year <= 2018).values
    te = ~tr
    o["n_train"], o["n_test"] = int(tr.sum()), int(te.sum())
    o["models"] = {}
    betas = {}
    for name, c in (
        ("Rank only", [0]),
        ("Rank + Elo", [0, 1]),
        ("Rank + Elo + surface Elo", [0, 1, 2]),
    ):
        b = fit(F[tr][:, c], y[tr])
        p = 1 / (1 + np.exp(-F[te][:, c] @ b))
        betas[name] = (c, b)
        o["models"][name] = {
            "logloss": round(
                float(-np.mean(y[te] * np.log(p) + (1 - y[te]) * np.log(1 - p))), 4
            ),
            "brier": round(float(np.mean((p - y[te]) ** 2)), 4),
            "acc": round(float(100 * np.mean((p > 0.5) == y[te])), 1),
            "beta": [round(float(v), 3) for v in b],
        }
        if prediction_tables is not None:
            matches = m.loc[te]
            swapped = flip[te]
            prediction_tables.append(
                pd.DataFrame(
                    {
                        "tournament_id": matches.tourney_id.to_numpy(),
                        "tournament": matches.slam.to_numpy(),
                        "tournament_date": matches.tourney_date.to_numpy(),
                        "year": matches.year.to_numpy(),
                        "surface": matches.surface.to_numpy(),
                        "match_num": matches.match_num.to_numpy(),
                        "model": name,
                        "player_a_id": np.where(
                            swapped, matches.loser_id, matches.winner_id
                        ),
                        "player_a_name": np.where(
                            swapped, matches.loser_name, matches.winner_name
                        ),
                        "player_b_id": np.where(
                            swapped, matches.winner_id, matches.loser_id
                        ),
                        "player_b_name": np.where(
                            swapped, matches.winner_name, matches.loser_name
                        ),
                        "player_a_win_probability": p,
                        "player_a_won": y[te].astype(int),
                    }
                )
            )
        if len(c) == 3:
            fav = np.maximum(p, 1 - p)
            hit = np.where(p > 0.5, y[te], 1 - y[te])
            bins = np.clip(((fav - 0.5) * 10).astype(int), 0, 4)
            o["calib"] = [
                {
                    "pred": round(float(100 * fav[bins == k].mean()), 1),
                    "obs": round(float(100 * hit[bins == k].mean()), 1),
                    "n": int((bins == k).sum()),
                }
                for k in range(5)
            ]
    return o, betas
