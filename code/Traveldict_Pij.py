from utils import *

users_and_facs_df = pd.read_excel("Sector dataset.xlsx", sheet_name="Sheet1")
users_and_facs_df.set_index('zipcode', inplace=True)


users = [int(i) for i in users_and_facs_df.index]
facs = [i for i in users_and_facs_df.index if users_and_facs_df.at[i, 'capacity'] > 0]

travel_dict = create_travel_dict(users_and_facs_df, users, facs)

travel_dict_filename = "instance_PostcodeSector_travel_dict.json.pbz2"

save_travel_dict(travel_dict, travel_dict_filename, abs_path=None)