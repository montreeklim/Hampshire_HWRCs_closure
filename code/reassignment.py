import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from utils import load_distance_dict, load_users_and_facs


def build_file_path(assignments_dir: Path, budget: int) -> Path:
    return assignments_dir / f"assignment_budget_{budget}_of_26.xlsx"


def median_distance_for(distance_dict, user_id, facility_id):
    try:
        distance = distance_dict[int(user_id)][int(facility_id)]
        if isinstance(distance, (list, tuple, np.ndarray, pd.Series)):
            return float(np.median(distance)) if len(distance) > 0 else np.nan
        return float(distance)
    except KeyError:
        return np.nan


def analyze_closed_facility_reassignments(baseline_df, compare_df, facility_name_map, population_lookup, distance_dict):
    """
    Analyze how users from closed facilities were reassigned in the comparison budget.
    Returns a DataFrame showing for each closed facility the proportion of users reassigned to each new facility,
    including median distance for each reassignment flow.
    """
    baseline_facs = set(baseline_df['facility'].unique())
    compare_facs = set(compare_df['facility'].unique())
    closed_facs = baseline_facs - compare_facs

    if not closed_facs:
        return pd.DataFrame()  # No closed facilities

    results = []
    for closed_fac_id in sorted(closed_facs):
        # Find users assigned to closed facility in baseline
        users_at_closed = baseline_df[baseline_df['facility'] == closed_fac_id]['user'].unique()
        total_users = len(users_at_closed)

        if total_users == 0:
            continue

        # Find where they were reassigned in compare budget
        reassigned = compare_df[compare_df['user'].isin(users_at_closed)].copy()
        reassigned['Population'] = reassigned['user'].map(population_lookup)

        closed_fac_name = facility_name_map.get(closed_fac_id, str(closed_fac_id))

        # Group by new facility and calculate proportions + distances
        for new_fac_id in reassigned['facility'].unique():
            users_to_new = reassigned[reassigned['facility'] == new_fac_id].copy()
            users_count = len(users_to_new)
            pop_sum = float(users_to_new['Population'].sum())
            proportion = users_count / total_users

            # Calculate median distance for this reassignment flow
            distances = [
                median_distance_for(distance_dict, user_id, new_fac_id)
                for user_id in users_to_new['user'].unique()
            ]
            distances = [d for d in distances if not np.isnan(d)]
            median_dist = float(np.median(distances)) if distances else np.nan

            new_fac_name = facility_name_map.get(new_fac_id, str(new_fac_id))

            results.append({
                'Closed Facility': closed_fac_name,
                'Closed Facility ID': closed_fac_id,
                'New Facility': new_fac_name,
                'New Facility ID': new_fac_id,
                'Users Reassigned': users_count,
                'Population Reassigned': pop_sum,
                'Proportion': proportion,
                'Percentage': proportion * 100.0,
                'Median Distance (miles)': median_dist,
            })

    return pd.DataFrame(results) if results else pd.DataFrame()


def main():
    parser = argparse.ArgumentParser(
        description="Compare the baseline budget_26_of_26 assignment against budgets 25 down to 9."
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent
    data_dir = project_root / "data"
    assignments_dir = project_root / "results" / "assignments"
    output_dir = project_root / "results" / "reassignment_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)

    users_and_facs_df = load_users_and_facs(
        users_and_facs_filename="Sector dataset.xlsx",
        abs_path=str(data_dir / "instances"),
    )
    distance_dict = load_distance_dict(
        distance_dict_filename="distance_dict.json.pbz2",
        abs_path=str(data_dir / "dictionaries"),
    )

    baseline_budget = 26
    compare_budgets = list(range(25, 8, -1))

    baseline_path = build_file_path(assignments_dir, baseline_budget)
    if not baseline_path.exists():
        raise FileNotFoundError(f"Baseline assignment not found: {baseline_path}")

    baseline_df = pd.read_excel(baseline_path, sheet_name="Assignments").dropna(subset=["user", "facility"])
    baseline_df = baseline_df[["user", "facility"]].copy()
    baseline_df["user"] = baseline_df["user"].astype(int)
    baseline_df["facility"] = baseline_df["facility"].astype(int)

    users_and_facs_df = users_and_facs_df.copy()
    users_and_facs_df.index = users_and_facs_df.index.astype(int)

    facility_name_map = {}
    if "Facility name" in users_and_facs_df.columns:
        facility_name_map = users_and_facs_df["Facility name"].astype(str).to_dict()

    population_lookup = users_and_facs_df["population"].to_dict()

    all_results = []

    for compare_budget in compare_budgets:
        compare_path = build_file_path(assignments_dir, compare_budget)
        if not compare_path.exists():
            print(f"Skipping budget {compare_budget}: file not found at {compare_path}")
            continue

        compare_df = pd.read_excel(compare_path, sheet_name="Assignments").dropna(subset=["user", "facility"])
        compare_df = compare_df[["user", "facility"]].copy()
        compare_df["user"] = compare_df["user"].astype(int)
        compare_df["facility"] = compare_df["facility"].astype(int)

        comparison_df = baseline_df.merge(
            compare_df,
            on="user",
            how="inner",
            suffixes=("_baseline", "_compare"),
        )

        changed_df = comparison_df[comparison_df["facility_baseline"] != comparison_df["facility_compare"]].copy()
        changed_df.rename(
            columns={
                "facility_baseline": "Old Facility ID",
                "facility_compare": "New Facility ID",
            },
            inplace=True,
        )

        changed_df["Population"] = changed_df["user"].map(population_lookup)
        changed_df["Old Facility"] = changed_df["Old Facility ID"].map(facility_name_map).fillna(changed_df["Old Facility ID"].astype(str))
        changed_df["New Facility"] = changed_df["New Facility ID"].map(facility_name_map).fillna(changed_df["New Facility ID"].astype(str))
        changed_df["Distance"] = changed_df.apply(
            lambda row: median_distance_for(distance_dict, row["user"], row["New Facility ID"]),
            axis=1,
        )

        changed_df = changed_df[
            ["user", "Old Facility ID", "Old Facility", "New Facility ID", "New Facility", "Population", "Distance"]
        ].copy()

        summary_df = (
            changed_df.groupby(["Old Facility", "New Facility"], as_index=False)
            .agg(
                Population=("Population", "sum"),
                Distance=("Distance", "median"),
            )
        )

        baseline_total = baseline_df.shape[0]
        changed_users = changed_df.shape[0]
        changed_population = float(changed_df["Population"].sum()) if not changed_df.empty else 0.0

        # Analyze closed facilities reassignments
        closed_fac_reassignment_df = analyze_closed_facility_reassignments(
            baseline_df, compare_df, facility_name_map, population_lookup, distance_dict
        )

        details_path = output_dir / f"reassignment_details_budget_{baseline_budget}_vs_{compare_budget}.xlsx"
        summary_path = output_dir / f"reassignment_summary_budget_{baseline_budget}_vs_{compare_budget}.xlsx"
        closed_fac_path = output_dir / f"closed_facility_reassignment_budget_{baseline_budget}_vs_{compare_budget}.xlsx"

        changed_df.to_excel(details_path, index=False)
        summary_df.to_excel(summary_path, index=False)
        if not closed_fac_reassignment_df.empty:
            closed_fac_reassignment_df.to_excel(closed_fac_path, index=False)

        all_results.append({
            "baseline_budget": baseline_budget,
            "compare_budget": compare_budget,
            "changed_users": changed_users,
            "baseline_total_users": baseline_total,
            "changed_population": changed_population,
            "details_path": str(details_path),
            "summary_path": str(summary_path),
            "closed_facility_path": str(closed_fac_path) if not closed_fac_reassignment_df.empty else "",
        })

        print(f"Compared budget {baseline_budget} against budget {compare_budget}.")
        print(f"Users changed: {changed_users} / {baseline_total}")
        print(f"Changed population: {changed_population:.0f}")
        print(f"Saved details to: {details_path}")
        print(f"Saved summary to: {summary_path}")
        if not closed_fac_reassignment_df.empty:
            print(f"Saved closed facility reassignments to: {closed_fac_path}")

    if all_results:
        pd.DataFrame(all_results).to_csv(output_dir / f"comparison_index_budget_{baseline_budget}.csv", index=False)


if __name__ == "__main__":
    main()
