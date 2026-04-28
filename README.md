# Optimising Household Waste Recycling Centre Closures in Hampshire

## About This Project
This project provides a data-driven evaluation of Hampshire County Council's proposals to close several Household Waste Recycling Centres (HWRCs) to meet medium-term budget targets. Using a quadratic optimization model, the study compares the Council's proposed closure plans against alternative configurations designed to balance resident accessibility with facility capacity. The findings demonstrate that making minor adjustments to the closure lists can prevent the remaining facilities from becoming severely overcrowded, while keeping travel distances manageable for the vast majority of residents. 

## 1. Quick Start: Running the Code

To run the model and generate the outputs, follow these steps:

1. **Install Python:** Ensure you have Python 3.10 or newer installed.
2. **Install Required Packages:** Open your terminal or command prompt and run:
   ```bash
   pip install pandas numpy geopy matplotlib scipy gurobipy folium plotly geopandas openpyxl adjustText
   ```
3. **Run the Model:** Execute the main assignment script from the repository's root folder:
   ```bash
   python code/main_assignment.py
   ```
4. **Generate the Visualisations:** Run these scripts to create the graphs and tables:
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
These maps show the geographic impact of closures. By viewing them in sequence (from 0 to 19 closures), you can see exactly how travel distances and facility congestion change across the county under different budget scenarios.

### B. Accessibility vs. Closures
**Location:** `results/accessibility_vs_closures.png`  
This plot illustrates the decline in overall public accessibility as more HWRCs are closed. It splits the data between the dense urban areas (Group B) and the more dispersed rural areas (Group A) to highlight the differing regional impacts as the network shrinks.

### C. Travel-Distance Percentiles
**Location:** `results/distance_percentiles_vs_closures.png`  
This graph tracks the 10th, 50th (median), and 90th percentile travel distances across the entire closure sequence. It allows you to easily see the impact on maximum travel times for residents living on the edges of the county, rather than just looking at the average. 

### D. Reassignment and Preference Data
* **Reassignment Tables (`results/reassignment_outputs/`):** Excel spreadsheets showing exactly how residents are redirected when specific facilities close.
* **Preference Model (`results/urban_vs_rural_willingness.png`):** A plot comparing the statistical travel-willingness curves for urban versus rural areas.
* **Max-Access Outputs (`results/max_access/`):** Additional tables detailing capacity limits and network utilization under a scenario that maximizes access.
