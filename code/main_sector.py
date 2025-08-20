# main.py

from utils import *
from model import *
from greedy_heuristic import *
from results import *
from Extension import *
import os
import numpy as np
import pandas as pd

if __name__ == '__main__':
    users_and_facs_df, travel_dict = load_input_data(users_and_facs_filename="Sector dataset.xlsx",
                                                     travel_dict_filename="instance_PostcodeSector_travel_dict.json.pbz2",
                                                     abs_path=None)
    users = [int(i) for i in users_and_facs_df.index]
    facs = [i for i in users_and_facs_df.index if users_and_facs_df.at[i, 'capacity'] > 0]
    #distance_dict = create_distance_dict(users_and_facs_df, users, facs)
    #save_distance_dict(distance_dict, distance_dict_filename="distance_dict.json.pbz2")
#    save_greedy_results(
#        users_and_facs_df,
#        travel_dict,
#        output_filename='greedy_results_Sector.xlsx',
#        cutoff=0.0,                           # **turn off** the 0.2 cutoff
#        strict_assign_to_one=False,          # or True if that’s how you ran your experiments
#        cap_factor=1.5,
#        max_access=False,
#        main_threads=1,
#        main_tolerance=5e-3,
#        main_time_limit=20_000,
#        post_threads=1,
#        post_tolerance=0.0
#    )
    distance_dict = load_distance_dict(distance_dict_filename="distance_dict.json.pbz2", abs_path=None)
    Assignment_excel(users_and_facs_df, travel_dict, users, facs, budget_factor=0.3, cutoff=0.0, distance_dict=distance_dict,
                     output_filename="Result_30%.xlsx")