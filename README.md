# Seed protection in Grand Slam tennis

## Setup

Keep the data archive beside the code repository:

```text
project/
├── tennis-seed-protection/
└── tennis-sackmann-archive-main/
    ├── atp/
    └── wta/
```

Download and extract the [data archive](https://github.com/Aneeshers/tennis-sackmann-archive),
or clone it alongside the repository. Keep the annual main-tour singles CSV files
for both tours: Elo ratings use historical matches.

Use a Python environment with NumPy, pandas, and SciPy installed:

```bash
python -m pip install numpy pandas scipy
```

## Run

From the code repository:

```bash
python run_analysis.py ../tennis-sackmann-archive-main
```

Adjust the data path if your archive has a different name or location. A full run
took about 5–6 minutes in the verified local environment.

The script creates `outputs/` if necessary and saves to `outputs/results.json`
inside the code repository, replacing the previous file. This default location
stays the same even when the script is launched from another directory.

For a separate comparison run:

```bash
python run_analysis.py ../tennis-sackmann-archive-main --output outputs/comparison.json
```

An explicit relative `--output` path is relative to your current working directory.
The original `seed_protection_analysis.py` command still works and accepts the same
arguments, including `--output`.

## Code layout

- `run_analysis.py`: command-line entry point and workflow coordinator.
- `src/data.py`: local CSV loading and Grand Slam selection.
- `src/models.py`: Elo ratings and match probability models.
- `src/simulation.py`: draw generation and tournament probability calculations.
- `src/analysis.py`: historical summaries and era comparisons.
- `src/constants.py`: shared group and round labels.
- `outputs/results.json`: saved numerical results.
- `report.pdf`: existing report; this command does not regenerate its figures or PDF.

## Data and modeling policies

- Raw CSVs stay unchanged. Loading normalizes surface labels and moves recognized
  entry codes out of seed fields when the entry field is empty or compatible.
  Remaining issues are reported, without automatically deleting duplicate candidates.
- The main study ends in 2025. Later records are excluded before calculating Elo,
  fitting models, summarizing history, or simulating tournaments.
- Historical advancement retains walkovers, retirements, and defaults. Walkovers
  and self-matches never update Elo or enter model fitting. The primary model also
  excludes retirements and defaults from both fitting and Elo updates.
- Unknown surfaces can update overall Elo, but not surface-specific Elo.
- Rankings remain missing in the loaded data. Models and simulated entrant ordering
  retain the rank-1,500 fallback as an assumption; no future or stale ranking is
  substituted. This fallback has not yet received a sensitivity analysis.
- Player IDs are not merged. Potential fragmented identities remain a limitation.
- Historical summaries distinguish replacement seed labels above 32 from unseeded
  players, preserving their original numbers. Conflicting seed labels remain flagged;
  no manual seed corrections are applied. Simulation groups still represent world
  ranking positions among entrants.
- Ratings are measured before each tournament and held fixed within it.

To compare inclusion of retirements and defaults, save a separate result:

```bash
python run_analysis.py ../tennis-sackmann-archive-main --include-incomplete --output outputs/include_incomplete.json
```

This changes only the retirement/default policy relative to the primary run; it
does not reproduce the original analysis's 2026-inclusive scope. Both runs keep
historical advancement records. The output records the selected policies.

`outputs/results.json` is the canonical output from the verified full run with
these policies and the rulebook draw placements below. Earlier comparison files
are not needed for the normal pipeline. `report.pdf` still contains older results
and must be revised before presenting it as a description of the updated pipeline.

## Draw formats

The 32-seed and 16-seed scenarios now use the exact draw lines in the 128-player
columns of the [2026 Official Grand Slam Rule Book, printed pp. 30–31](https://www.world.tennis/media/5986/grand-slam-rulebook-2026-f2.pdf#page=35).
Seeds 1 and 2 occupy lines 1 and 128. The remaining seeds are independently
randomized within groups 3–4, 5–8, 9–12, 13–16, 17–24, and 25–32, using the
positions transcribed in `src/constants.py`. The 16-seed scenario stops after
13–16. Remaining entrants fill vacant lines uniformly at random. The unseeded
scenario randomizes all entrants.

We apply this documented format to historical entrant fields ranked by world
ranking. We do not recreate each event's historical seed-selection rules,
withdrawals, or replacement placements. In particular, these draws do not reproduce
Wimbledon's former men's surface-based seeding.

Each format uses the same entrants and fixed player strengths. The primary model
uses 10,000 sampled brackets per event and format; the rank-only model uses 2,000.
Advancement probabilities are calculated exactly within each sampled bracket and
then averaged. A fixed random seed makes runs reproducible in the same environment.
The normal run command above writes these results to `outputs/results.json`.

Data: Jeff Sackmann, CC BY-NC-SA 4.0.
