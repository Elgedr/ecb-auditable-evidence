"""Every fixed number of the analysis (DESIGN.md §9 D5 and the rows named
beside each). One file, hashed at analysis-freeze; a change after the
freeze is a new analysis version."""

from datetime import date

# --- draws for the decision model (§6.3.3) ---------------------------
N_DRAWS = 10_000
SEED_CRITERION_WEIGHTS = 63      # main, hypercube and level by level alike
SEED_SOURCE_WEIGHTS = 71
SEED_LEANING = 66

# --- document bootstrap (the paired comparisons use the same resamples) --------------
BOOTSTRAP_REPLICATES = 10_000
SEED_BOOTSTRAP = 92

# --- metric response test (§7.5) -------------------------------------------------------------
METRIC_RESPONSE_RATES = tuple(range(0, 101, 10))     # per cent
METRIC_RESPONSE_REPEATS = 20
SEED_METRIC_RESPONSE = 7

# --- adjudication and coder mix ------------------------------------------------
SEED_ADJUDICATION = 86
CODER_MIXES = 1_000
SEED_CODER_MIX = 94

# --- thresholds ------------------------------------------------------------------------------
MIN_GOLD_CLAIMS = 20             # §7.2: per-criterion figures and the typology; row 72
SMALL_GAP = 0.10                 # predictions row 13: mean absolute difference; also the near-tie gap
SMALL_GAP_MODAL_AGREE = 7        # predictions row 13: same modal decision at 7 or more of 8 meetings
QUIET_THRESHOLD = 0.20           # predictions row 3
ALPHA_TENTATIVE = 0.667
ALPHA_RELIABLE = 0.800
CENTRAL_WEIGHT_MIN_DRAWS = 500   # §6.3.4: central weights not interpreted below this

# --- dates -----------------------------------------------------------------------------------
RELEASE_DATE = date(2025, 12, 11)        # §7.6: the model snapshot's release date
PREVIOUS_HOLD_BEFORE = date(2022, 7, 21) # rung 1b: before this meeting the previous decision is hold
SMA_FROM = date(2023, 10, 26)            # predictions rows 5, 6, 9: first new-format round

# --- the decision model (§5.4.5, §6.3; DESIGN.md §5) ------------------------------------------
# The fifteen criteria in the order of every weight column (draws, CSV for R, local priorities)
CRITERION_ORDER = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8",
                   "B1", "B3", "B4", "B5", "B6", "C1", "C2")
PILLARS = {"A": CRITERION_ORDER[:8], "B": CRITERION_ORDER[8:13], "C": CRITERION_ORDER[13:]}
# The attribution types by rank, 1 first (§5.4.5, confirmed 14.11: the codebook's order,
# claims/sheet.py ATTRIBUTIONS). Source-weight draws are stored by rank; this maps a claim's
# type to its rank.
SOURCE_RANK = ("ecb_institutional", "ecb_board_named", "ecb_governor_named", "ecb_source_unnamed",
               "external_named", "external_unnamed", "journalist")
TIE_TOLERANCE = 1e-12            # §6.3.4: alternatives this close to the top score share the first rank
QUIET_MODAL_CHANGES = 2          # predictions rows 3, 7, 25: run (1)'s modal outcome changes at 2 or more meetings
SEPTEMBER_2023 = "2023-09-14"    # predictions row 17: every RQ2 summary also without this meeting
NEAR_TIE = 0.10                  # predictions row 13: two leading acceptabilities less than this apart
