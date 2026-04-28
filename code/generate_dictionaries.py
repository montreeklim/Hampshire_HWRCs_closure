"""
Script for generating user-facility travel probability dictionary (P_ij)
and distance dictionary based on the Sector dataset.
"""

from pathlib import Path
from utils import *


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_ROOT / "data" / "instances" / "Sector dataset.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "data" / "dictionaries"
TRAVEL_FILENAME = "instance_PostcodeSector_travel_dict.json.pbz2"
DISTANCE_FILENAME = "distance_dict.json.pbz2"


if __name__ == '__main__':
	OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

	# Load input data from the sector dataset.
	users_and_facs_df = pd.read_excel(INPUT_FILE)
	users_and_facs_df.set_index('zipcode', inplace=True)
	users = [int(i) for i in users_and_facs_df.index]
	capacity = pd.to_numeric(users_and_facs_df['capacity'], errors='coerce').fillna(0.0)
	facs = capacity[capacity > 0.0].index.tolist()

	# Create and save travel probability dictionary (P_ij).
	travel_dict = create_travel_dict(users_and_facs_df, users, facs)
	save_travel_dict(
		travel_dict,
		travel_dict_filename=TRAVEL_FILENAME,
		abs_path=str(OUTPUT_DIR),
	)

	# Create and save distance dictionary.
	distance_dict = create_distance_dict(users_and_facs_df, users, facs)
	save_distance_dict(
		distance_dict,
		distance_dict_filename=DISTANCE_FILENAME,
		abs_path=str(OUTPUT_DIR),
	)

	travel_path = OUTPUT_DIR / TRAVEL_FILENAME
	distance_path = OUTPUT_DIR / DISTANCE_FILENAME
	if not travel_path.exists() or not distance_path.exists():
		raise FileNotFoundError(
			f"Expected outputs not found. Travel: {travel_path.exists()} Distance: {distance_path.exists()}"
		)

	print(f"Saved travel_dict: {travel_path}")
	print(f"Saved distance_dict: {distance_path}")
