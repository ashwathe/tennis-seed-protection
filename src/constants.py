"""Labels shared by the original analysis steps."""

SLAMS = ["Australian Open", "Roland Garros", "Wimbledon", "US Open"]
GROUPS = ["1-2", "3-4", "5-8", "9-16", "17-32", "33+"]
# Historical groups use actual seed labels; simulation groups use entrant ranks.
HIST_GROUPS = ["1-2", "3-4", "5-8", "9-16", "17-32", "Replacement seed", "Unseeded"]
STUDY_END_YEAR = 2025
RO = {"R128": 0, "R64": 1, "R32": 2, "R16": 3, "QF": 4, "SF": 5, "F": 6}

# 2026 Official Grand Slam Rule Book, printed pp. 30–31 (PDF pp. 35–36).
# https://www.world.tennis/media/5986/grand-slam-rulebook-2026-f2.pdf
# One-based draw lines. The 128-player 16-seed and 32-seed columns agree
# through seed 16; the latter adds the two final groups below.
SEED_POSITIONS_128 = {
    (3, 4): (33, 96),
    (5, 8): (32, 64, 65, 97),
    (9, 12): (17, 49, 80, 112),
    (13, 16): (16, 48, 81, 113),
    (17, 24): (9, 24, 41, 56, 73, 88, 105, 120),
    (25, 32): (8, 25, 40, 57, 72, 89, 104, 121),
}
