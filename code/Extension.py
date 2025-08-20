import os
import json
import bz2
import _pickle as cPickle
from model import *
import numpy as np
import pandas as pd
from geopy import distance



# Distance dict

def create_distance_dict(users_and_facs_df, users, facs):
    """
    Create a dictionary of straight-line distances (in miles) between users and facilities.

    :param users_and_facs_df: DataFrame containing user & facility spatial info
    :param users: list of user IDs
    :param facs: list of facility IDs
    :return: distance_dict[i][j] = distance in miles between user i and facility j
    """
    distance_dict = {i: {} for i in users}
    
    for i in users:
        print('user', i)
        lat_1 = users_and_facs_df.at[i, 'centroid_lat']
        lon_1 = users_and_facs_df.at[i, 'centroid_lon']
        
        for j in facs:
            lat_2 = users_and_facs_df.at[j, 'rc_centroid_lat']
            lon_2 = users_and_facs_df.at[j, 'rc_centroid_lon']
            dist_mi = distance.distance((lat_1, lon_1), (lat_2, lon_2)).miles
            distance_dict[i][j] = dist_mi

    with open('distance_dict.json', 'w') as outfile:
        json.dump(distance_dict, outfile)

    return distance_dict


def save_distance_dict(distance_dict, distance_dict_filename, abs_path=None):
    if not abs_path:
        abs_path = os.getcwd() + "\\own_results"
    if not os.path.exists(abs_path):
        os.makedirs(abs_path)
    with bz2.BZ2File(abs_path + "\\" + distance_dict_filename, "w") as f:
        cPickle.dump(distance_dict, f)


def load_distance_dict(distance_dict_filename="distance_dict.json.pbz2", abs_path=None):
    if not abs_path:
        abs_path = os.getcwd() + "\\data"
    data = bz2.BZ2File(abs_path + "\\" + distance_dict_filename, 'rb')
    distance_dict = cPickle.load(data)
    distance_dict = {int(i): {int(j): distance_dict[i][j] for j in distance_dict[i]} for i in distance_dict}
    return distance_dict

####################################################################################################################
def Assignment_excel(users_and_facs_df, travel_dict, users, facs, distance_dict,
                        output_filename="AssignmentResults.xlsx", budget_factor=1.0, strict_assign_to_one=False,
                        cap_factor=1.5, cutoff=0.2, max_access=False, main_threads=1, main_tolerance=5e-3,
                        main_time_limit=20000, main_print_sol=False, main_log_file=None, main_preqlinearize=-1,
                        post_threads=1, post_tolerance=0.0, post_print_sol=False, post_log_file=None,
                        post_preqlinearize=-1):

    # Step 1: Solve model
    is_feasible, results = solve_model_naively(users_and_facs_df, travel_dict, users, facs, budget_factor, strict_assign_to_one,
                                                cap_factor, cutoff, max_access, main_threads, main_tolerance,
                                                main_time_limit, main_print_sol, main_log_file, main_preqlinearize,
                                                post_threads, post_tolerance, post_print_sol, post_log_file,
                                                post_preqlinearize)

    if not is_feasible:
        print("Model infeasible. No output generated.")
        return

    # Step 2: Build assignment dataframe
    assignment_records = []
    for i, j in results["solution_details"]["assignment"].items():
        if j is None:
            print("Exist user who is not assigned to any facility")
            continue
        user_type = users_and_facs_df.loc[i, 'regional spatial type']
        fac_type = users_and_facs_df.loc[j, 'regional spatial type']
        distance = distance_dict[i][j]
        assignment_records.append({
            'user': i,
            'facility': j,
            'distance': distance,
            'user_type': user_type,
            'facility_type': fac_type
        })

    assignment_df = pd.DataFrame(assignment_records)

    # Step 3: Compute percentiles for user-to-assigned-facility distances
    percentiles = list(range(10, 101, 10))
    distances = assignment_df['distance']
    if len(distances) == 0:
        print("No valid assignments to compute percentiles.")
        return

    values = [np.percentile(distances, p) for p in percentiles]

    summary_df = pd.DataFrame({
        "Percentile": [f"{p}th" for p in percentiles],
        "User → Assigned Facility Distance (miles)": values
    })

    results["percentile_analysis"] = dict(zip([f"{p}th" for p in percentiles], values))

    # Step 4: Save Excel file
    output_dir = os.path.join(os.getcwd(), "own_results")
    os.makedirs(output_dir, exist_ok=True)
    full_output_path = os.path.join(output_dir, output_filename)

    with pd.ExcelWriter(full_output_path) as writer:
        assignment_df.to_excel(writer, sheet_name="Assignments", index=False)
        summary_df.to_excel(writer, sheet_name="Percentile Summary", index=False)

    print("Success. Results saved to:", full_output_path)