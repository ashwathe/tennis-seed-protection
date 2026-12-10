"""Read, minimally clean, and check local match CSVs without modifying them."""

import glob
import warnings

import pandas as pd

from .constants import RO, SLAMS


def clean_data(d):
    """Normalize surfaces and separate recognized entry codes from seed numbers.

    Missing rankings and replacement seed numbers are left as recorded. Conflicting
    or unrecognized seed labels are retained for validation, rather than guessed.
    """
    d = d.copy()
    surfaces = {s.lower(): s for s in ("Hard", "Clay", "Grass", "Carpet")}
    d["surface"] = d.surface.map(
        lambda s: (
            surfaces.get(s.strip().lower(), s.strip()) if isinstance(s, str) else s
        )
    )
    for side in ("winner", "loser"):
        seed, entry = f"{side}_seed", f"{side}_entry"
        labels = d[seed].astype("string").str.strip().str.upper()
        entries = d[entry].astype("string").str.strip().str.upper()
        recognized = labels.isin(["Q", "WC", "LL"])
        empty_entry = entries.isna() | entries.eq("")
        compatible = empty_entry | entries.eq(labels)
        move = recognized & compatible
        d.loc[move & empty_entry, entry] = labels[move & empty_entry]
        d.loc[move, seed] = float("nan")
        numbers = pd.to_numeric(d[seed], errors="coerce")
        d[seed] = d[seed].where(numbers.isna(), numbers)
    return d


def validate_data(d):
    """Return issue counts without dropping or repairing any records.

    Duplicate pairings are candidates for review (round-robin rematches can be
    legitimate). Bracket checks apply only to the selected Slams from 2002 onward.
    """
    issues = {
        "self_matches": int(d.winner_id.eq(d.loser_id).sum()),
        "duplicate_match_key_rows": int(
            d.duplicated(["tourney_id", "match_num"], keep=False).sum()
        ),
        "duplicate_pairing_candidate_rows": int(
            d.duplicated(
                ["tourney_id", "round", "winner_id", "loser_id"], keep=False
            ).sum()
        ),
    }
    people = []
    for side in ("winner", "loser"):
        seed = d[f"{side}_seed"]
        numeric_seed = pd.to_numeric(seed, errors="coerce")
        issues[f"{side}_unresolved_seed_label_rows"] = int(
            (seed.notna() & numeric_seed.isna()).sum()
        )
        labels = seed.astype("string").str.strip().str.upper()
        entries = d[f"{side}_entry"].astype("string").str.strip().str.upper()
        issues[f"{side}_seed_entry_conflict_rows"] = int(
            (
                labels.isin(["Q", "WC", "LL"])
                & entries.notna()
                & entries.ne("")
                & entries.ne(labels)
            ).sum()
        )
        people.append(
            pd.DataFrame(
                {
                    "tourney_id": d.tourney_id,
                    "player_id": d[f"{side}_id"],
                    "seed": numeric_seed,
                    "rank": d[f"{side}_rank"],
                }
            )
        )
    players = pd.concat(people, ignore_index=True)
    distinct = players.groupby(["tourney_id", "player_id"])[["seed", "rank"]].nunique()
    issues["inconsistent_player_event_seeds"] = int(distinct.seed.gt(1).sum())
    issues["inconsistent_player_event_rankings"] = int(distinct["rank"].gt(1).sum())

    expected = dict(zip(RO, (64, 32, 16, 8, 4, 2, 1)))
    incomplete = 0
    slams = grand_slam_matches(d)
    for _, event in slams[slams.year >= 2002].groupby("tourney_id"):
        entrants = set(event.winner_id) | set(event.loser_id)
        counts = event["round"].value_counts().to_dict()
        incomplete += len(entrants) != 128 or counts != expected
    issues["incomplete_modern_slam_events"] = int(incomplete)
    return issues


def load(root, t):
    fs = sorted(glob.glob(f"{root}/{t}/{t}_matches_[12]*.csv"))
    d = pd.concat([pd.read_csv(f, low_memory=False) for f in fs], ignore_index=True)
    d["year"] = d.tourney_date // 10000
    d = d.sort_values(
        ["tourney_date", "tourney_id", "match_num"], kind="stable"
    ).reset_index(drop=True)
    d = clean_data(d)
    issues = {name: count for name, count in validate_data(d).items() if count}
    if issues:
        warnings.warn(
            f"{t.upper()} data checks (records retained): {issues}",
            UserWarning,
            stacklevel=2,
        )
    return d


def grand_slam_matches(d):
    """Select the same Grand Slam records as the original script."""
    g = d[
        (d.tourney_level == "G")
        & d.tourney_name.str.lower().isin([s.lower() for s in SLAMS])
        & d["round"].isin(RO)
    ].copy()
    g["slam"] = g.tourney_name.replace({"Us Open": "US Open"})
    return g
