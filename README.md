# Optimising Household Waste Recycling Centre Closures in Hampshire

This project studies what happens to travel distance and accessibility when Household Waste Recycling Centres (HWRCs) are closed in Hampshire. The model compares different closure budgets and shows how people are reassigned to the remaining facilities.

If you only want the results, start with the files in `results/`. The most important outputs are the heatmaps, the accessibility graph, and the distance-percentile graph.

## Quick Start

1. Install Python 3.10 or newer.
2. Install the required packages:

```bash
pip install pandas numpy geopy matplotlib scipy gurobipy folium plotly geopandas openpyxl adjustText
```

3. Run the model scripts from the repository root:

```bash
python code/main_assignment.py
```

4. Create the figures and summary tables:

```bash
python code/heatmap_plot_Hampshire.py
python code/plot_closures_graph.py
python code/reassignment.py
python code/preference_models.py
```

5. Open the results in the `results/` folder.

---

## What To Look At

### 1. Heatmaps of closures

The heatmaps in `results/heat_maps/` show how travel distance changes as the number of closures increases. Read them as a sequence from 0 closures up to 19 closures, with each step showing a new budget scenario. As closures increase, the colors shift toward longer travel distances because more residents are reassigned to fewer open facilities.

If you want a moving image or video, the easiest route is to convert the heatmap sequence into PNG files and combine them into a GIF or MP4 with a tool like `ffmpeg`. The repository currently saves one static map per scenario.

### 2. Accessibility vs closures

`results/accessibility_vs_closures.png` shows how overall accessibility changes as closures increase. It also separates the result into Group A and Group B so the impact on different areas is easier to compare.

### 3. Travel-distance percentiles vs closures

`results/distance_percentiles_vs_closures.png` shows the 10th, 50th, and 90th percentile travel distances. This gives a simple picture of how the full travel pattern changes, not just the average.

### 4. Reassignment tables

`results/reassignment_outputs/` contains Excel summaries that show which users moved from one facility to another when comparing budget 26 against lower budgets.

### 5. Max-access outputs

`results/max_access/` contains the outputs for the max-access scenario, including the HWRC utilisation tables and the associated Group A/B summaries.

### 6. Preference model plot

`results/urban_vs_rural_willingness.png` compares the fitted travel-willingness curves for urban and rural areas.

## Where Results Are Saved

Most generated outputs now go into `results/`:

- `results/heat_maps/` - heatmap PDFs for each budget scenario
- `results/reassignment_outputs/` - reassignment tables
- `results/max_access/` - max-access tables and summaries
- `results/accessibility_results.csv` - closure comparison summary table
- `results/accessibility_vs_closures.png` - accessibility plot
- `results/distance_percentiles_vs_closures.png` - travel-distance percentile plot
- `results/urban_vs_rural_willingness.png` - fitted willingness model plot
