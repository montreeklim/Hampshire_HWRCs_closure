"""
Script for generating user-facility travel probability dictionary (P_ij)
and distance dictionary based on the Sector dataset.
"""

from utils import *

# Load input data
users_and_facs_df = pd.read_excel("./data/Sector dataset.xlsx", sheet_name="Sheet1")
users_and_facs_df.set_index('zipcode', inplace=True)
users = [int(i) for i in users_and_facs_df.index]
facs = [i for i in users_and_facs_df.index if users_and_facs_df.at[i, 'capacity'] > 0]

# Create and save travel probability dictionary (P_ij)
travel_dict = create_travel_dict(users_and_facs_df, users, facs)
save_travel_dict(travel_dict, travel_dict_filename= "instance_PostcodeSector_travel_dict.json.pbz2")

# Create and save distance dictionary
distance_dict = create_distance_dict(users_and_facs_df, users, facs)
save_distance_dict(distance_dict, distance_dict_filename="distance_dict.json.pbz2")