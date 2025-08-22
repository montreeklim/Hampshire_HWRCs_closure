"""
Main file to run the Assignment_excel function.
"""
from utils import *
from model import *
from results import *
import os
import numpy as np
import pandas as pd



if __name__ == '__main__':
    users_and_facs_df, travel_dict = load_input_data(users_and_facs_filename="Sector dataset.xlsx",
                                                     travel_dict_filename="instance_PostcodeSector_travel_dict.json.pbz2",
                                                     abs_path=None)
    users = [int(i) for i in users_and_facs_df.index]
    facs = [i for i in users_and_facs_df.index if users_and_facs_df.at[i, 'capacity'] > 0]
    distance_dict = load_distance_dict(distance_dict_filename="distance_dict.json.pbz2", abs_path=None)
    Assignment_excel(users_and_facs_df, travel_dict, users, facs, budget_factor=1.0, cap_factor=1.0, cutoff=0.0, distance_dict=distance_dict,
                     output_filename="Result_100%.xlsx")