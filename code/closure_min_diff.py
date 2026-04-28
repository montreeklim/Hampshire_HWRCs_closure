import argparse
import os
import re
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from utils import load_distance_dict, load_input_data


HWRC_ORDER = [
    "Andover", "Basingstoke", "Eastleigh", "Gosport", "Segensworth", "Waterlooville", "Winchester", "Alton",
    "Efford", "Farnborough", "Havant", "Netley", "Aldershot", "Bordon", "Casbrook", "Hedge End",
    "Marchwood", "Petersfield", "Somerley", "Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney",
    "Hayling Island", "Southampton", "Portsmouth"
]

TARGETS_BY_CLOSURE = {
    5: [
        "53.67", "81.53", "52.20", "69.99", "73.56", "71.89", "53.70", "66.92", "79.74", "117.00",
        "83.31", "53.91", "40.86", "74.94", "47.11", "135.78", "59.24", "52.72", "66.63", "---", "---",
        "---", "---", "---", "61.03", "69.95"
    ],
    12: [
        "54.88", "81.64", "75.87", "69.99", "86.31", "85.97", "55.68", "141.01", "95.25", "153.67",
        "83.31", "121.23", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---",
        "---", "---", "86.28", "69.98"
    ],
    17: [
        "54.88", "219.74", "93.57", "70.35", "127.66", "157.08", "60.63", "---", "---", "---", "---",
        "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---", "---",
        "158.99", "101.69"
    ],
}

FORCED_CLOSED_BY_CLOSURE = {
    5: ["Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney", "Hayling Island"],
    12: [
        "Aldershot", "Bordon", "Casbrook", "Hedge End", "Marchwood", "Petersfield", "Somerley",
        "Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney", "Hayling Island"
    ],
    17: [
        "Alton", "Efford", "Farnborough", "Havant", "Netley", "Aldershot", "Bordon", "Casbrook", "Hedge End",
        "Marchwood", "Petersfield", "Somerley", "Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney",
        "Hayling Island"
    ],
}


def norm(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("Portmouth", "Portsmouth")
    return s.lower()


def extract_prefix(s: str) -> str:
    s = str(s).strip().upper()
    m = re.match(r"^([A-Z]{1,3})", s)
    return m.group(1) if m else ""


def format_utilization_table(facility_names, util_rate, util_sol, y_sol):
    model_pct_full = 100.0 * np.asarray(util_sol, dtype=float)
    hcc_pct_full = 100.0 * util_rate
    diff_full = model_pct_full - hcc_pct_full

    def fmt_target(v):
        return "---" if np.isnan(v) else f"{v:.2f}%"

    def fmt_pct(v):
        return f"{v:.2f}%"

    def fmt_diff(v):
        return "---" if np.isnan(v) else f"{v:+.2f}%"

    df = pd.DataFrame({
        "Site": facility_names,
        "HCC utilization": [fmt_target(v) for v in hcc_pct_full],
        "Model utilization": [fmt_pct(v) for v in model_pct_full],
        "Difference": [fmt_diff(v) for v in diff_full],
        "Open": pd.Series((y_sol > 0.5).astype(int)).map({1: "Yes", 0: "No"}),
    })

    order_map = {name.lower(): i for i, name in enumerate(HWRC_ORDER)}
    df["Site_norm"] = df["Site"].str.strip().str.lower().str.replace("portmouth", "portsmouth", regex=False)
    df["order"] = df["Site_norm"].map(order_map)
    return df.sort_values("order", na_position="last").drop(columns=["Site_norm", "order"])


def compute_group_outputs(users_and_facs_df, facility, user_to_facility_model_idx, distance_dict, closure, results_dir):
    rows = []
    for user_key, j in user_to_facility_model_idx.items():
        j_key = facility.index[j]
        d = distance_dict.get(user_key, {}).get(j_key)
        if d is not None:
            rows.append({"user": user_key, "facility_model_idx": j, "facility_key": j_key, "distance_miles": d})

    assign_df = pd.DataFrame(rows)
    if assign_df.empty:
        print("No assignments with distances found; cannot compute A/B medians.")
        return

    pc_user_col = None
    for c in users_and_facs_df.columns:
        cl = c.lower()
        if ("postcode sector" in cl) or ("postcode sectors" in cl) or (cl == "postcode") or ("postcode" in cl):
            pc_user_col = c
            break
    if pc_user_col is None:
        users_and_facs_df["__pc_fallback__"] = users_and_facs_df.index
        pc_user_col = "__pc_fallback__"

    user_pc = users_and_facs_df[pc_user_col].astype(str).str.strip().str.upper()
    user_prefix = user_pc.map(extract_prefix)
    assign_df["user_prefix"] = assign_df["user"].map(user_prefix)

    if "regional spatial type" not in users_and_facs_df.columns:
        raise ValueError("Column 'regional spatial type' not found in users_and_facs_df.")

    regional_type = users_and_facs_df["regional spatial type"].astype(str).str.lower().fillna("")

    def is_urban(v):
        v = v.strip().lower()
        return ("urban" in v) and not ("rural" in v)

    urban_series = regional_type.apply(is_urban)
    assign_df["is_urban"] = assign_df["user"].map(urban_series).fillna(False)

    group_a_prefixes = {"BH", "GU", "RG", "SP"}
    group_b_prefixes = {"SO", "PO"}

    def label_row(row):
        pref = row["user_prefix"]
        urban = bool(row["is_urban"])
        if (pref in group_a_prefixes) and urban:
            return "A"
        if pref in group_b_prefixes:
            return "B"
        return "Other"

    assign_df["group"] = assign_df.apply(label_row, axis=1)

    med = assign_df.groupby("group")["distance_miles"].median().rename("median_miles")
    cnt = assign_df["group"].value_counts().rename("count")
    summary = pd.concat([med, cnt], axis=1).reset_index()

    a_med = med.get("A", np.nan)
    b_med = med.get("B", np.nan)
    delta = (b_med - a_med) if (pd.notna(a_med) and pd.notna(b_med)) else np.nan
    summary["delta_B_minus_A_miles"] = np.where(summary["group"] == "B", delta, np.nan)

    def q(series):
        s = series.dropna()
        return pd.Series({
            "p10": s.quantile(0.10) if not s.empty else np.nan,
            "p50": s.quantile(0.50) if not s.empty else np.nan,
            "p90": s.quantile(0.90) if not s.empty else np.nan,
        })

    quantiles = assign_df.groupby("group")["distance_miles"].apply(q).reset_index()

    out_ab = results_dir / f"groupAB_from_model_assignment_{closure}.csv"
    out_q = results_dir / f"groupAB_quantiles_from_model_{closure}.csv"
    summary.to_csv(out_ab, index=False)
    quantiles.to_csv(out_q, index=False)
    print(f"Saved: {out_ab} and {out_q}")


def run_closure_scenario(closure, users_and_facs_df, travel_dict, distance_dict, results_dir):
    print(f"\n=== Running closure={closure} ===")

    users = [int(i) for i in users_and_facs_df.index]
    capacity_series = pd.to_numeric(users_and_facs_df["capacity"], errors="coerce").fillna(0.0)
    if closure == 5:
        facs = capacity_series[capacity_series > 0.0].index.tolist()
    else:
        facs = users_and_facs_df[users_and_facs_df["Tier"] >= 0].index.tolist()

    facility = users_and_facs_df.loc[facs].copy()
    facility_names = [re.sub(r"\s+", " ", n).strip() for n in facility["Facility name"].astype(str).tolist()]
    c = pd.to_numeric(facility["capacity"], errors="coerce").fillna(0.0).to_numpy(dtype=float)

    user_keys = list(distance_dict.keys())
    i_count = len(user_keys)
    j_count = len(facility)

    u = pd.to_numeric(users_and_facs_df["population"], errors="coerce").fillna(0.0)

    p_matrix = np.array(
        [[travel_dict.get(i, {}).get(j, 0.0) for j in facility.index] for i in user_keys],
        dtype=float,
    )

    targets = TARGETS_BY_CLOSURE[closure]
    council_map = {
        norm(name): (np.nan if val.strip() == "---" else float(val) / 100.0)
        for name, val in zip(HWRC_ORDER, targets)
    }
    util_rate = np.array([council_map.get(norm(fname), np.nan) for fname in facility_names], dtype=float)
    target_idx = np.where(~np.isnan(util_rate))[0]

    m = gp.Model(f"FacilityLocation_closure_{closure}")
    y = m.addMVar(shape=j_count, vtype=GRB.BINARY, name="y")
    util_var = m.addMVar(shape=j_count, lb=0.0, ub=3.0, vtype=GRB.CONTINUOUS, name="util_var")
    x = m.addMVar(shape=(i_count, j_count), vtype=GRB.BINARY, name="x")

    name_to_idx = {norm(n): j for j, n in enumerate(facility_names)}
    for nm in FORCED_CLOSED_BY_CLOSURE[closure]:
        j = name_to_idx.get(norm(nm))
        if j is not None:
            y[j].UB = 0.0
        else:
            print(f"Warning: forced-closed site not found in data: {nm}")

    m.addConstr(gp.quicksum(y[j] for j in range(j_count)) == j_count - closure, name=f"exactly_J_minus_{closure}_open")
    m.addConstrs((gp.quicksum(x[i, j] for j in range(j_count)) == 1 for i in range(i_count)), name="assign_one")
    m.addConstrs((x[i, j] <= y[j] for i in range(i_count) for j in range(j_count)), name="assign_to_open")

    m.addConstrs(
        (gp.quicksum(u[user_keys[i]] * p_matrix[i, j] * x[i, j] for i in range(i_count)) == c[j] * util_var[j]
         for j in range(j_count)),
        name="util_identity"
    )

    eps = 0.3 if closure == 17 else 0.2
    m.addConstrs((util_var[j] >= util_rate[j] * (1 - eps) * y[j] for j in target_idx), name="band_lower")
    m.addConstrs((util_var[j] <= util_rate[j] * (1 + eps) * y[j] for j in target_idx), name="band_upper")

    if closure == 5:
        big_m = 1e6
        d = np.zeros((i_count, j_count), dtype=float)
        for i_idx, i in enumerate(user_keys):
            for j_idx, j_key in enumerate(facility.index):
                dist = distance_dict.get(i, {}).get(j_key)
                d[i_idx, j_idx] = float(dist) if dist is not None else big_m

        m.setObjective(
            gp.quicksum((u[user_keys[i]] * p_matrix[i, j]) * (d[i, j] ** 2) * x[i, j] for i in range(i_count) for j in range(j_count)),
            GRB.MINIMIZE,
        )
    else:
        m.setObjective(
            gp.quicksum((util_rate[j] - util_var[j]) * (util_rate[j] - util_var[j]) for j in target_idx),
            GRB.MINIMIZE,
        )

    m.Params.MIPGap = 0.005
    m.Params.TimeLimit = 3600
    m.optimize()

    if m.status not in [GRB.OPTIMAL, GRB.TIME_LIMIT, GRB.SUBOPTIMAL]:
        raise RuntimeError(f"Model did not return a usable solution for closure={closure} (status={m.status}).")

    util_sol = util_var.X
    y_sol = y.X

    out_df = format_utilization_table(facility_names, util_rate, util_sol, y_sol)
    out_fac = results_dir / f"hwrc_utilization_comparison_closed_{closure}.csv"
    out_df.to_csv(out_fac, index=False)
    print(f"Saved: {out_fac}")

    x_sol = x.X
    assign_i, assign_j = np.where(x_sol > 0.5)
    user_to_facility_model_idx = {user_keys[i]: j for i, j in zip(assign_i, assign_j)}
    compute_group_outputs(
        users_and_facs_df,
        facility,
        user_to_facility_model_idx,
        distance_dict,
        closure,
        results_dir,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run combined closure min-diff scenarios.")
    parser.add_argument(
        "--closures",
        nargs="+",
        type=int,
        default=[5, 12, 17],
        help="Closure scenarios to run (choose from 5 12 17).",
    )
    args = parser.parse_args()

    invalid = [c for c in args.closures if c not in TARGETS_BY_CLOSURE]
    if invalid:
        raise ValueError(f"Unsupported closures: {invalid}. Use only 5, 12, 17.")

    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent
    results_dir = project_root / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(project_root)

    users_and_facs_df, travel_dict = load_input_data(
        users_and_facs_filename="Sector dataset.xlsx",
        travel_dict_filename="instance_PostcodeSector_travel_dict.json.pbz2",
        abs_path=None,
    )
    users_and_facs_df.set_index("zipcode", inplace=True)
    distance_dict = load_distance_dict(distance_dict_filename="distance_dict.json.pbz2", abs_path=None)

    for closure in args.closures:
        run_closure_scenario(closure, users_and_facs_df, travel_dict, distance_dict, results_dir)

