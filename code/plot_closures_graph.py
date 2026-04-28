#!/usr/bin/env python3
"""
Compute accessibility level and distance percentiles vs number of closures.

Accessibility = 100 * sum_i W_i / sum_i population_i,
where W_i = sum_j P(d_ij) * x_ij * pop_i for each postcode sector i.

We compute this for:
  - Overall population
  - Group A: URBAN sectors with prefixes {BH, GU, RG, SP}
  - Group B: all sectors with prefixes {SO, PO}

We also compute 10th, 50th, 90th percentile travel distances for:
  - Overall
  - Group A
  - Group B

Requirements:
  - Sector dataset.xlsx
  - instance_PostcodeSector_travel_dict.json.pbz2
  - Optimal_*.xlsx assignment files (one per scenario)

Assumes the Optimal_*.xlsx files contain a sheet "Assignments" with columns:
  - 'user'     (postcode sector index, matching users_and_facs_df.index)
  - 'facility' (assigned facility index)

You must already have in utils:
  - load_input_data
  - create_distance_dict
  - create_travel_dict
"""

import re
from pathlib import Path
import bz2
import pickle

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from utils import *

# ---------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------

USERS_AND_FACS_FILE = "Sector dataset.xlsx"
TRAVEL_DICT_FILE    = "instance_PostcodeSector_travel_dict.json.pbz2"

# (file_name, number_of_closures)
SOLUTIONS = [(f"assignment_budget_{k}_of_26.xlsx", 26 - k) for k in range(9, 27)]

GROUP_A_PREFIXES = {"BH", "GU", "RG", "SP"}   # urban only
GROUP_B_PREFIXES = {"SO", "PO"}               # urban only

REQUIRE_URBAN_FOR_A = True

# ---------------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------------

def pick_col(df, candidates, contains=False):
    """Return the first column matching any of candidates (case-insensitive)."""
    def norm(s): return re.sub(r"[^a-z0-9]+", "", str(s).lower())
    look = {norm(c): c for c in df.columns}
    if isinstance(candidates, str):
        candidates = [candidates]
    keys = [norm(c) for c in candidates]
    for k in keys:
        if k in look:
            return look[k]
    if contains:
        for k, v in look.items():
            if any(t in k for t in keys):
                return v
    return None


def extract_prefix(postcode: str) -> str:
    """Return letters before first digit (e.g., 'RG21 3' → 'RG')."""
    s = str(postcode).strip().upper()
    m = re.match(r"^([A-Z]{1,3})", s)
    return m.group(1) if m else ""


def looks_urban(value: str) -> bool:
    """
    Heuristic: mark as urban if the text contains 'urban' and does NOT
    contain signals of 'rural only'.
    """
    s = str(value).strip().lower()
    if not s:
        return False
    has_urban = "urban" in s
    rural_only = "rural only" in s or (("rural" in s) and ("urban" not in s))
    return bool(has_urban and not rural_only)


def build_group_metadata(users_and_facs_df: pd.DataFrame, user_keys):
    """
    From users_and_facs_df, build:
      - prefix for each user
      - is_urban for each user
      - population for each user
    aligned to user_keys (list of indices).
    """
    df = users_and_facs_df.copy()

    # Try to find postcode column
    postcode_col = (pick_col(df, ["Postcode Sectors", "Postcode",
                                  "postcode sectors", "postcode"], contains=True)
                    or pick_col(df, ["postcode"], contains=True))
    if postcode_col is None:
        raise ValueError("Could not find a postcode column in Sector dataset (for prefixes).")

    df["postcode_key"] = df[postcode_col].astype(str).str.strip().str.upper()

    # Urban/rural column
    urban_col = (pick_col(df, ["urban", "urban/rural", "regional spatial type",
                               "settlement type", "ruc"], contains=True)
                 or pick_col(df, ["regionalsptype", "urbanrural", "settlement"],
                             contains=True))

    if urban_col is None:
        if REQUIRE_URBAN_FOR_A:
            raise ValueError(
                "Could not find an urban/rural column in Sector dataset. "
                "Add such a column or set REQUIRE_URBAN_FOR_A = False."
            )
        else:
            print("⚠️ No urban/rural column found; treating all sectors as urban for Group A.")
            df["__is_urban__"] = True
            urban_col = "__is_urban__"

    df["urban_raw"] = df[urban_col]
    if pd.api.types.is_bool_dtype(df["urban_raw"]):
        df["is_urban"] = df["urban_raw"].astype(bool)
    else:
        df["is_urban"] = df["urban_raw"].apply(looks_urban)

    # Population column
    pop_col = pick_col(df, ["population", "pop", "residents", "people"], contains=True)
    if pop_col is None:
        raise ValueError("Could not find a population column in Sector dataset.")

    df["population"] = pd.to_numeric(df[pop_col], errors="coerce").fillna(0.0)

    # Restrict to user_keys and align index
    meta = df.loc[user_keys, ["postcode_key", "is_urban", "population"]].copy()
    meta["prefix"] = meta["postcode_key"].apply(extract_prefix)

    return meta


def compute_accessibility(assign_df, travel_dict, meta):
    """
    assign_df: DataFrame with at least ['user', 'facility'] columns.
               One row per user (postcode sector) in the optimal solution.

    travel_dict: nested dict, travel_dict[i][j] = P(d_ij)
                 (willingness / discount factor in [0,1])

    meta: DataFrame indexed by user id (same i as in assign_df['user']),
          with columns: ['prefix', 'is_urban', 'population']

    Computes:
        access = 100 * sum_i sum_j (P(d_ij) * x_ij * pop_i) / sum_i pop_i
    and analogously for Group A and Group B.
    """

    assign = assign_df.copy()
    assign["user"] = assign["user"].astype(int)
    assign["facility"] = assign["facility"].astype(int)

    # Meta is indexed by user id (0..N-1)
    user_ids = list(meta.index)
    pos = {u: k for k, u in enumerate(user_ids)}

    # Arrays aligned with user_ids
    pop_array = meta["population"].to_numpy()
    Wi = np.zeros(len(user_ids), dtype=float)  # stores sum_j P(d_ij)*x_ij*pop_i

    missing_pairs = 0
    for _, row in assign.iterrows():
        i = int(row["user"])
        j = int(row["facility"])
        if i not in pos:
            continue
        k = pos[i]
        try:
            P_ij = travel_dict[i][j]  # this is P(d_ij)
        except KeyError:
            missing_pairs += 1
            continue

        # x_ij = 1 for this (i,j), so contribution is P(d_ij) * pop_i
        Wi[k] = P_ij * pop_array[k]

    if missing_pairs > 0:
        print(f"⚠️ Missing {missing_pairs} (i,j) pairs in travel_dict; treated as 0 contribution.")

    # Overall accessibility: 100 * sum_i Wi / sum_i pop_i
    total_W = Wi.sum()
    total_pop = pop_array.sum()
    overall = 100.0 * total_W / total_pop if total_pop > 0 else np.nan

    # Group A: BH/GU/RG/SP & urban
    is_A = meta["prefix"].isin(GROUP_A_PREFIXES) & (meta["is_urban"] == True)
    # Group B: SO/PO & urban
    is_B = meta["prefix"].isin(GROUP_B_PREFIXES) & (meta["is_urban"] == True)

    WA = Wi[is_A.values].sum()
    popA = pop_array[is_A.values].sum()
    accA = 100.0 * WA / popA if popA > 0 else np.nan

    WB = Wi[is_B.values].sum()
    popB = pop_array[is_B.values].sum()
    accB = 100.0 * WB / popB if popB > 0 else np.nan

    print("Counts by group:", {
        "A": int(is_A.sum()),
        "B": int(is_B.sum()),
        "Other": int((~is_A & ~is_B).sum()),
    })
    print(f"  Overall accessibility: {overall:.2f}%")
    print(f"  Group A accessibility: {accA:.2f}%")
    print(f"  Group B accessibility: {accB:.2f}%")

    return {"overall": overall, "group_A": accA, "group_B": accB}


def compute_distance_percentiles(assign_df, distance_dict, meta):
    """
    Compute 10th/50th/90th percentiles of travel distances
    for overall population, Group A, and Group B.

    assign_df: DataFrame with columns ['user', 'facility']
    distance_dict: dict such that distance_dict[i][j] = distance (miles)
    meta: DataFrame indexed by user with ['prefix','is_urban','population']
    """
    assign = assign_df.copy()
    assign["user"] = assign["user"].astype(int)
    assign["facility"] = assign["facility"].astype(int)

    user_ids = list(meta.index)
    pos = {u: k for k, u in enumerate(user_ids)}

    distances = np.full(len(user_ids), np.nan, dtype=float)

    missing_pairs = 0
    for _, row in assign.iterrows():
        i = int(row["user"])
        j = int(row["facility"])
        if i not in pos:
            continue
        k = pos[i]
        try:
            distances[k] = distance_dict[i][j]
        except KeyError:
            missing_pairs += 1
            distances[k] = np.nan

    if missing_pairs > 0:
        print(f"⚠️ Warning: {missing_pairs} missing distance pairs in distance_dict.")

    isA = meta["prefix"].isin(GROUP_A_PREFIXES) & (meta["is_urban"] == True)
    isB = meta["prefix"].isin(GROUP_B_PREFIXES) & (meta["is_urban"] == True)

    def pct(arr):
        arr = arr[~np.isnan(arr)]
        return {
            "p10": np.percentile(arr, 10),
            "p50": np.percentile(arr, 50),
            "p90": np.percentile(arr, 90),
        }

    return {
        "overall": pct(distances),
        "A": pct(distances[isA.values]),
        "B": pct(distances[isB.values]),
    }


# ---------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------

def main():
    # Base directories
    CODE_DIR    = Path(__file__).parent
    RESULTS_DIR = CODE_DIR.parent / "results"   # ..\Hampshire_HWRC_closure\results
    DATA_DIR    = CODE_DIR.parent / "data"      # ..\Hampshire_HWRC_closure\data

    # Load users_and_facs directly from instances directory
    users_and_facs_path = DATA_DIR / "instances" / USERS_AND_FACS_FILE
    users_and_facs_df = pd.read_excel(users_and_facs_path)
    
    # Load travel dict from dictionaries directory (pickle format)
    travel_dict_path = DATA_DIR / "dictionaries" / TRAVEL_DICT_FILE
    with bz2.BZ2File(str(travel_dict_path), 'rb') as f:
        travel_dict_base = pickle.load(f)

    # Load distance and travel dicts from files instead of creating them
    distance_dict_path = DATA_DIR / "dictionaries" / "distance_dict.json.pbz2"
    with bz2.BZ2File(str(distance_dict_path), 'rb') as f:
        distance_dict = pickle.load(f)
    
    # Use the already-loaded travel_dict_base
    travel_dict = travel_dict_base

    # Group metadata (prefix, is_urban, population) aligned to user ids
    users = [int(i) for i in users_and_facs_df.index]
    user_keys = users
    meta = build_group_metadata(users_and_facs_df, user_keys)
    meta.index = user_keys  # ensure index matches user IDs exactly

    # Loop over assignment_budget_*.xlsx assignments
    results = []
    for fname, n_closures in SOLUTIONS:
        fpath = RESULTS_DIR / "assignments" / fname
        if not fpath.exists():
            print(f"⚠️ Skipping {fname}: file not found at {fpath}")
            continue

        print(f"\n=== Processing {fname} (closures = {n_closures}) ===")

        assign_df = pd.read_excel(fpath, sheet_name="Assignments")

        acc = compute_accessibility(assign_df, travel_dict, meta)
        dist_pct = compute_distance_percentiles(assign_df, distance_dict, meta)

        results.append({
            "file": fname,
            "closures": n_closures,

            # accessibility
            "access_overall": acc["overall"],
            "access_group_A": acc["group_A"],
            "access_group_B": acc["group_B"],

            # overall distance percentiles
            "p10_overall": dist_pct["overall"]["p10"],
            "p50_overall": dist_pct["overall"]["p50"],
            "p90_overall": dist_pct["overall"]["p90"],

            # Group A
            "p10_A": dist_pct["A"]["p10"],
            "p50_A": dist_pct["A"]["p50"],
            "p90_A": dist_pct["A"]["p90"],

            # Group B
            "p10_B": dist_pct["B"]["p10"],
            "p50_B": dist_pct["B"]["p50"],
            "p90_B": dist_pct["B"]["p90"],
        })

    if not results:
        print("No results computed; check SOLUTIONS and file names.")
        return

    res_df = pd.DataFrame(results).sort_values("closures")

    # Save outputs in the project results folder
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = RESULTS_DIR / "accessibility_results.csv"
    res_df.to_csv(out_csv, index=False)
    print(f"\n💾 Saved accessibility results to: {out_csv.resolve()}")
    print(res_df.to_string(index=False))

    # ------------------------------------------------------------------
    # Common plotting config
    # ------------------------------------------------------------------
    colors = {
        "overall": "C0",   # blue
        "A": "C1",         # orange
        "B": "C2",         # green
    }

    closures = res_df["closures"].to_numpy()
    max_closures = int(closures.max())
    tick_step = 2 if max_closures > 10 else 1
    x_ticks = np.arange(0, max_closures + 1, tick_step)

    # ------------------------------------------------------------------
    # Plot 1: Accessibility vs number of closures
    # ------------------------------------------------------------------
    fig1, ax = plt.subplots(figsize=(8, 4.5))

    ax.plot(
        closures, res_df["access_overall"],
        linewidth=1.8, color=colors["overall"], label="Overall"
        )
    ax.plot(
        closures, res_df["access_group_A"],
        linewidth=1.8, color=colors["A"], label="Group A"
        )
    ax.plot(
        closures, res_df["access_group_B"],
        linewidth=1.8, color=colors["B"], label="Group B"
        )

    ax.set_xlabel("Number of closures")
    ax.set_ylabel("Accessibility level (%)")
    # ax.set_title("Accessibility vs number of HWRC closures")
    ax.set_xticks(x_ticks)

    # Add a bit of padding on y-axis for readability
    ymin = np.floor(res_df[["access_overall", "access_group_A",
                            "access_group_B"]].min().min() / 5) * 5
    ymax = np.ceil(res_df[["access_overall", "access_group_A",
                           "access_group_B"]].max().max() / 5) * 5
    ax.set_ylim(ymin - 1, ymax + 1)

    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=False)
    fig1.tight_layout()

    out_png = RESULTS_DIR / "accessibility_vs_closures.png"
    fig1.savefig(out_png, dpi=300)
    print(f"📈 Saved accessibility plot to: {out_png.resolve()}")

    # ------------------------------------------------------------------
    # Plot 2: distance percentiles for Overall, Group A, Group B
    #         (all in one plot, clean legend)
    # ------------------------------------------------------------------
    from matplotlib.lines import Line2D

    fig2, ax = plt.subplots(figsize=(8, 4))

    # --- 10th percentile (dashed) ---
    ax.plot(
        res_df["closures"], res_df["p10_overall"],
        linestyle="--", color=colors["overall"]
    )
    ax.plot(
        res_df["closures"], res_df["p10_A"],
        linestyle="--", color=colors["A"]
    )
    ax.plot(
        res_df["closures"], res_df["p10_B"],
        linestyle="--", color=colors["B"]
    )

    # --- 50th percentile (solid median) ---
    ax.plot(
        res_df["closures"], res_df["p50_overall"],
        linestyle="-", color=colors["overall"]
    )
    ax.plot(
        res_df["closures"], res_df["p50_A"],
        linestyle="-", color=colors["A"]
    )
    ax.plot(
        res_df["closures"], res_df["p50_B"],
        linestyle="-", color=colors["B"]
    )

    # --- 90th percentile (dotted) ---
    ax.plot(
        res_df["closures"], res_df["p90_overall"],
        linestyle=":", color=colors["overall"]
    )
    ax.plot(
        res_df["closures"], res_df["p90_A"],
        linestyle=":", color=colors["A"]
    )
    ax.plot(
        res_df["closures"], res_df["p90_B"],
        linestyle=":", color=colors["B"]
    )

    ax.set_xlabel("Number of closures")
    ax.set_ylabel("Travel distance (miles)")
    ax.set_xticks(range(0, res_df["closures"].max() + 1, 2))
    # ax.set_title("Travel-distance percentiles vs number of HWRC closures")
    ax.grid(True, linestyle="--", alpha=0.5)

    # --------- tidy, two-part legend ---------
    # legend 1: groups (colors)
    group_handles = [
        Line2D([0], [0], color=colors["overall"], lw=2),
        Line2D([0], [0], color=colors["A"], lw=2),
        Line2D([0], [0], color=colors["B"], lw=2),
    ]
    group_labels = ["Overall", "Group A", "Group B"]

    # legend 2: percentiles (line styles)
    style_handles = [
        Line2D([0], [0], color="black", lw=2, linestyle="--"),
        Line2D([0], [0], color="black", lw=2, linestyle="-"),
        Line2D([0], [0], color="black", lw=2, linestyle=":"),
    ]
    style_labels = ["p10", "p50 (median)", "p90"]

    leg1 = ax.legend(group_handles, group_labels,
                     loc="upper left", frameon=False)
    leg2 = ax.legend(style_handles, style_labels,
                     loc='upper center', frameon=False)
    ax.add_artist(leg1)  # so both legends show

    fig2.tight_layout()

    out_png2 = RESULTS_DIR / "distance_percentiles_vs_closures.png"
    fig2.savefig(out_png2, dpi=300)
    print(f"📈 Saved distance-percentile plot to: {out_png2.resolve()}")





if __name__ == "__main__":
    main()
