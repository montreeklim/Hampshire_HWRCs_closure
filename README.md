# Optimising Household Waste Recycling Centre Closures in Hampshire

## About This Project
This project provides a data-driven evaluation of Hampshire County Council's proposals to close several Household Waste Recycling Centres (HWRCs) to meet medium-term budget targets. Using a quadratic optimization model, the study compares the Council's proposed closure plans against alternative configurations designed to balance resident accessibility with facility capacity. The findings demonstrate that making minor adjustments to the closure lists can prevent the remaining facilities from becoming severely overcrowded, while keeping travel distances manageable for the vast majority of residents. 

## 1. Quick Start: Running the Code (Skip if only need to view the results)

To run the model and generate the outputs, follow these steps:

1. **Clone the Repository:** Open your terminal or command prompt and clone the project to your local machine, then navigate into the folder:
   ```bash
   git clone https://github.com/35436506/Hampshire_HWRC_closure.git
   cd Hampshire_HWRC_closure
   ```
2. **Install Python:** Ensure you have Python 3.10 or newer installed.
3. **Install Required Packages:** Run the following command to install the necessary dependencies:
   ```bash
   pip install pandas numpy geopy matplotlib scipy gurobipy folium plotly geopandas openpyxl adjustText
   ```
4. **Run the Model:** Execute the main assignment script from the repository's root folder:
   ```bash
   python code/main_assignment.py
   ```
5. **Generate the Visualisations:** Run these scripts to create the graphs and tables:
   ```bash
   python code/heatmap_plot_Hampshire.py
   python code/plot_closures_graph.py
   python code/reassignment.py
   python code/preference_models.py
   ```

## 2. Viewing the Plots and Results

Once the code finishes running, all outputs are automatically saved in the `results/` folder. Here are the key files to review:

### A. Closure Heatmaps
**Location:** `results/heat_maps/`  
These maps show the geographic impact of closures. By viewing them in sequence (from 0 to 17 closures), the following figure displays the changes of travel distances and facility utilizations across the county under different budget scenarios.
<img src="results/heat_maps/closures_slideshow.gif" width="800" alt="Hampshire HWRC Closures Slideshow">

### B. Accessibility vs. Closures
**Location:** `results/accessibility_vs_closures.png`  

This plot illustrates the decline in overall public accessibility as more HWRCs are closed. It splits the data between the dense urban areas (Group B) and the more dispersed rural areas (Group A) to highlight the differing regional impacts as the network shrinks.

<img src="results/accessibility_vs_closures.png" width="800" alt="Accessibility vs. Closures">

### C. Travel-Distance Percentiles
**Location:** `results/distance_percentiles_vs_closures.png`  

This graph tracks the 10th, 50th (median), and 90th percentile travel distances across the entire closure sequence. It allows you to easily see the impact on maximum travel times for residents living on the edges of the county, rather than just looking at the average. 

<img src="results/distance_percentiles_vs_closures.png" width="800" alt="Travel-Distance Percentiles">

### D. Reassignment

* **Reassignment Tables (`results/reassignment_outputs/`):** Excel spreadsheets showing exactly how residents are redirected to alternative locations when specific facilities close. 

To visualize these traffic shifts, the maps below illustrate the reassignment patterns when 1, 5, and 12 facilities are closed:

**1 Facility Closed:**
<br>
<img src="results/reassignment_outputs/map_reassignment_close_1.png" width="800" alt="Reassignment Map: 1 Closure">

**5 Facilities Closed:**
<br>
<img src="results/reassignment_outputs/map_reassignment_close_5.png" width="800" alt="Reassignment Map: 5 Closures">

**12 Facilities Closed:**
<br>
<img src="results/reassignment_outputs/map_reassignment_close_12.png" width="800" alt="Reassignment Map: 12 Closures">

* **Max-Access Outputs (`results/max_access/`):** Additional tables detailing capacity limits and network utilization under a scenario that maximizes access.
