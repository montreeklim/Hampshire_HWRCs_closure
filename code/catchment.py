"""
Catchment Population Calculation Script
"""


import pandas as pd
from geopy.distance import geodesic

def C_j(users_and_facs_filename="users_and_facilities.xlsx",output_path="S1_result",abs_path=None):
    # read the Excel data
    df = pd.read_excel(users_and_facs_filename, sheet_name='Sheet1')
    
    # Step 1: Initialize — creat the recycle centre group R, then set G_r = 0
    centers_df = df[df['rc_centroid_lat'].notna()][['zipcode','rc_centroid_lat','rc_centroid_lon']].copy()  #centres dataframe, we pick the useful data
    centers_df.columns = ['center_id','lat','lon']                                                           #from the rows whose rc_centroid_lat column is 
    centers_df['catchment_pop'] = 0.0                                                                        #not empty.
    centers_df.set_index('center_id', inplace=True)
    
    # Step 2: For every unit, in the paper, this is grid cells, in our Hampshire case it is parishes
    cells_df = df[['zipcode','population','centroid_lat','centroid_lon']].copy()         # create the data frame for all parishes.
    cells_df.columns = ['cell_id','pop','lat','lon']
    cells_df.set_index('cell_id', inplace=True)
    
    for cell_id, cell in cells_df.iterrows():
        lat_z = cell['lat']; lon_z = cell['lon']; U_z = cell['pop']
        
        # Step 3: M ← ∅; ε ← 0
        M = set()
        epsilon = 0.0
    
        # Steps 4–9: enlarge the box untill M is not empty
        while not M:
            # Step 5: ε ← ε + 0.1, loop
            epsilon += 0.1
            # Step 6: updating the box, make it larger
            lat_l, lat_u = lat_z - epsilon, lat_z + epsilon
            lon_l, lon_u = lon_z - epsilon, lon_z + epsilon
            # Step 7: finding the recycle centre in the box
            for r, rc in centers_df.iterrows():
                if lat_l < rc['lat'] < lat_u and lon_l < rc['lon'] < lon_u:
                    # Step 8: add into M
                    M.add(r)
        # Step 9: At this time, M is not empty.
    
        # Step 10: Then start to find the nearest recycle centre r* in the M and its distance d*
        d_star, r_star = float('inf'), None
        for r in M:
            d = geodesic((lat_z, lon_z), (centers_df.at[r,'lat'], centers_df.at[r,'lon'])).miles
            if d < d_star:
                d_star, r_star = d, r
    
        # Step 11: compute d
        d_edge = geodesic((lat_z, lon_z), (lat_z, lon_z + epsilon)).miles
    
        # Step 12: if d* ≥ d，then it is possible that the centre outside box is closer to the location.
        if d_star >= d_edge:
            # Step 13: ε ← ε * (d* / d)
            epsilon *= (d_star / d_edge)
            # Step 14: update the box
            lat_l, lat_u = lat_z - epsilon, lat_z + epsilon
            lon_l, lon_u = lon_z - epsilon, lon_z + epsilon
            # Step 15: adding the new centres in new box
            for r, rc in centers_df.iterrows():
                if r not in M and lat_l < rc['lat'] < lat_u and lon_l < rc['lon'] < lon_u:
                    M.add(r)
            # Steps 16–18: rechoose the nearest recycle centre r*
            d_star, r_star = float('inf'), None
            for r in M:
                d = geodesic((lat_z, lon_z), (centers_df.at[r,'lat'], centers_df.at[r,'lon'])).miles
                if d < d_star:
                    d_star, r_star = d, r
    
        # Step 19: G_{r*} += U_z
        centers_df.at[r_star, 'catchment_pop'] += U_z
    
    # Step 20: output the Excel
    output_path = output_path
    centers_df.reset_index()[['center_id','lat','lon','catchment_pop']].to_excel(output_path, index=False)
    
    print("success")

C_j(users_and_facs_filename="./data/instances/Sector dataset.xlsx",
    output_path="./own_results/Catchment_capacity.xlsx"
)