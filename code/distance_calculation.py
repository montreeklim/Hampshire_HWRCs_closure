import pandas as pd
import os

# 1. Define the directory path and filename
directory = os.path.join('own_results', 'assignments')
filename = 'Result_closed_0_new_cap.xlsx'

# 2. Construct the full file path
full_path = os.path.join(directory, filename)

# 3. Read the Excel file into a DataFrame (robust to changing column positions)
raw_df = pd.read_excel(full_path)


def find_column(df, aliases):
    """Find a column in df by matching normalized aliases."""
    norm_to_original = {str(c).strip().lower(): c for c in df.columns}
    for alias in aliases:
        key = alias.strip().lower()
        if key in norm_to_original:
            return norm_to_original[key]
    return None


facility_col = find_column(raw_df, ["facility", "assigned facility", "facility_id", "assigned_facility"])
population_col = find_column(raw_df, ["population", "pop"])
distance_col = find_column(raw_df, ["distance", "dist", "distance_miles", "distance (miles)"])

missing_cols = [
    name for name, col in [
        ("facility", facility_col),
        ("distance", distance_col),
    ] if col is None
]

if missing_cols:
    raise ValueError(
        f"Missing required columns: {missing_cols}. Available columns: {list(raw_df.columns)}"
    )

if population_col is None:
    print("Population column not found; using population=1 for each row.")
    df = raw_df[[facility_col, distance_col]].rename(
        columns={
            facility_col: "facility",
            distance_col: "distance",
        }
    )
    df["population"] = 1.0
else:
    df = raw_df[[facility_col, population_col, distance_col]].rename(
        columns={
            facility_col: "facility",
            population_col: "population",
            distance_col: "distance",
        }
    )

df["facility"] = pd.to_numeric(df["facility"], errors="coerce")
df["population"] = pd.to_numeric(df["population"], errors="coerce")
df["distance"] = pd.to_numeric(df["distance"], errors="coerce")
df = df.dropna(subset=["facility", "population", "distance"])

total_weighted_distance = (df['distance'] * df['population']).sum()
print(f"Total Weighted Distance: {total_weighted_distance:,.0f}")

# Define the quantiles you want to calculate
quantiles_to_calculate = [0.10, 0.50, 0.90]

# Calculate percentiles for the original DataFrame
original_percentiles = df['distance'].quantile(quantiles_to_calculate)
print("\nOriginal Assignments (df):")
print(original_percentiles)

original_facility_indices = [
    10, 24, 29, 40, 44, 48, 61, 67, 73, 98, 103, 108, 131, 139, 152, 198,
    200, 202, 207, 212, 217, 225, 238, 241, 250, 257
]

facility_names = [
    "Somerley", "Aldershot", "Farnborough", "Petersfield", "Alton", "Bordon",
    "Hayling Island", "Gosport", "Segensworth", "Portmouth", "Waterlooville",
    "Havant", "Basingstoke", "Hartley Wintney", "Southampton", "Winchester",
    "Alresford", "Hedge End", "Netley", "Bishops Waltham", "Marchwood",
    "Efford", "Fair Oak", "Casbrook", "Eastleigh", "Andover"
]

# closed_fac_names = ["Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney", "Hayling Island"]

# new_assign_names = ["Winchester", "Hedge End", "Hedge End", "Farnborough", "Havant"]
# new_distance = [8, 6, 4, 8, 7]

# closed_fac_names = ["Aldershot", "Bordon", "Casbrook", "Hedge End", "Marchwood", "Petersfield", "Somerley", "Alresford", "Bishops Waltham", "Fair Oak", "Hartley Wintney", "Hayling Island"]

# new_assign_names = [
#     "Farnborough",
#     "Alton",
#     "Eastleigh",
#     "Netley",
#     "Southampton",
#     "Waterlooville",
#     "Efford",
#     "Winchester",
#     "Netley",
#     "Eastleigh",
#     "Farnborough",
#     "Havant"
# ]

new_distance = [
    6,
    7,
    8,
    4,
    5,
    13,
    19,
    8,
    9,
    6,
    8,
    7
]


# Optional reassignment inputs. If not provided, reassignment step is skipped.
if "closed_fac_names" not in globals():
    closed_fac_names = []
if "new_assign_names" not in globals():
    new_assign_names = []


# --- 2. Create a Reassignment Map ---

# First, create a map from facility names to their original IDs
name_to_id_map = dict(zip(facility_names, original_facility_indices))

# Now, build a map from the closed facility ID to its new assignment info
reassignment_map = {}
if closed_fac_names and new_assign_names:
    if len(closed_fac_names) != len(new_assign_names) or len(closed_fac_names) != len(new_distance):
        raise ValueError("closed_fac_names, new_assign_names, and new_distance must have the same length.")

    for i, closed_name in enumerate(closed_fac_names):
        closed_id = name_to_id_map.get(closed_name)
        if closed_id:
            new_name = new_assign_names[i]
            new_id = name_to_id_map[new_name]
            reassignment_map[closed_id] = {'new_id': new_id, 'new_dist': new_distance[i]}
else:
    print("No reassignment lists provided; skipping reassignment updates.")
print("--- Reassignment Map ---")
print(reassignment_map)

# --- 3. Update the DataFrame with New Assignments ---

# It's good practice to work on a copy
new_df = df.copy()

for closed_id, new_info in reassignment_map.items():
    # Find all rows where users are assigned to the now-closed facility
    mask = new_df['facility'] == closed_id
    
    # Update the facility ID and distance for those users
    new_df.loc[mask, 'facility'] = new_info['new_id']
    new_df.loc[mask, 'distance'] = new_info['new_dist']

print("\n--- Updated Assignments DataFrame (showing changes) ---")
print(new_df)

# --- 4. Calculate the New Total Weighted Distance ---

# Use the same calculation on the updated DataFrame
new_total_weighted_distance = (new_df['distance'] * new_df['population']).sum()
print(f"New Total Weighted Distance: {new_total_weighted_distance:,.0f}")
percentage_increase = (new_total_weighted_distance - total_weighted_distance) / total_weighted_distance * 100
print(f"\nIncrease by: {percentage_increase:.2f}%")

new_percentiles = new_df['distance'].quantile(quantiles_to_calculate)
print("\nNew Assignments (new_df):")
print(new_percentiles)