"""
Main file to run the Assignment_excel function.
"""
from utils import *
from model import *
from results import *
import results
import os
import numpy as np
import pandas as pd



if __name__ == '__main__':
    
    users_and_facs_df, travel_dict = load_input_data(
        users_and_facs_filename="Sector dataset.xlsx",
        travel_dict_filename="instance_PostcodeSector_travel_dict.json.pbz2",
        abs_path=None
    )
    distance_dict = load_distance_dict(
        distance_dict_filename="distance_dict.json.pbz2",
        abs_path=None
    )
    users = [int(i) for i in users_and_facs_df.index]
    capacity = pd.to_numeric(users_and_facs_df['capacity'], errors='coerce').fillna(0.0)
    facs = capacity[capacity > 0.0].index.tolist()

    assignment_excel = getattr(results, "Assignment_excel")

    for numerator in range(26, 7, -1):
        budget_factor = numerator / 26
        output_filename = f"assignment_budget_{numerator}_of_26.xlsx"

        print(f"Running assignment with budget_factor={budget_factor:.6f} ({numerator}/26)...")
        assignment_excel(
            users_and_facs_df,
            travel_dict,
            users,
            facs,
            budget_factor=budget_factor,
            cap_factor=1.0,
            cutoff=0.0,
            distance_dict=distance_dict,
            output_filename=output_filename
        )