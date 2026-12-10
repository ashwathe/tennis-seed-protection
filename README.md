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

The refactored analysis was verified using Python 3.13.5, NumPy 2.1.3,
pandas 2.2.3, and SciPy 1.15.3. The original and refactored full runs produced
byte-for-byte identical results before the output-location change.

Data: Jeff Sackmann, CC BY-NC-SA 4.0.
