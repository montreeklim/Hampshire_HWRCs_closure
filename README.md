# Optimising Household Waste Recycling Centre Closures in Hampshire

This project applies a quadratic optimization model to the real-world challenge of selectively closing Household Waste Recycling Centres (HWRCs). Faced with significant budget pressures, Hampshire County Council proposed closing a number of its 24 facilities. This research provides a **data-driven framework** to guide such decisions, aiming to achieve cost savings while minimising negative impacts on public accessibility and ensuring fairness across the remaining network.

At the core of this project is a **Mixed-Integer Quadratic Programming (MIQP)** model that assigns users (postcode sectors) to facilities. The model jointly prioritises:
- **Accessibility** – keeping travel burden low for residents
- **Fairness** – balancing utilisation across open facilities

For policy context, see the **Hampshire County Council Future Services Consultation** documents and the **Policy Brief** in this repository. This case study demonstrates how theoretical optimisation models can inform **public policy and infrastructure decisions**.

---

## Citing Related Work

Please cite the following foundational studies that inform the model design:

- Schmitt, C., & Singh, B. (2023). *Quadratic optimization models for balancing preferential access and fairness: Formulations and optimality conditions*. **INFORMS Journal on Computing**.  
- Schmidt, M., & Singh, B. (2023). *Selectively closing recycling centers in Bavaria: Reforming policy and reducing disparities*. **Networks**.

---

## Repository Content

- **01_Data/**
  - `Sector dataset.xlsx` — User & facility data: populations, centroids (lat/lon), spatial type (rural/urban), and initial HWRC capacities.
  - `instance_PostcodeSector_travel_dict.json.pbz2` — Pre-computed travel probabilities \(P_{ij}\) from postcode sector *i* to facility *j*.
  - `distance_dict.json.pbz2` — Pre-computed straight-line distances (geodesic) between each user–facility pair.

- **02_Code/**
  - `main_sector.py` — Entry point to run scenarios for Hampshire.
  - `model.py` — Pyomo MIQP model (access–fairness trade-off).
  - `greedy_heuristic.py` — Fast feasible starting solution.
  - `utils.py` — I/O helpers, travel-probability utilities, and configuration.
  - `Traveldict_Pij.py` — Script to (re)build the travel-probability dictionary.
  - `plotting.py`, `results.py` — Plot & table generation from model outputs.
  - `figures_and_tables.py` — Reproduce key figures/tables end-to-end.
  - `Extension.py` — Extra utilities (e.g., `Assignment_excel`) and scenario summaries.

- **03_Results/**
  - Figures (e.g., `overall_access.pdf`, `distance_percentiles.pdf`) and tables in `.xlsx` detailing performance, fairness (PoF), and assignments per scenario (e.g., `Result_80%.xlsx`).

- **04_Reports/**
  - `Policy Brief_initial draft_1.7.pdf` — Summary for policymakers.
  - `future-services-consultation-hwrc.pdf` — Official context document.

---

## Requirements to Run Code

- **Python** ≥ 3.10
- **Pyomo** — Modelling language for optimisation.
- **Gurobi** — MIQP solver (free academic licences available).
- **pandas**, **NumPy** — Data handling.
- **Matplotlib**, **SciPy** — Plots & basic statistics (e.g., KDE).
- **Geopy** — Geodesic distances.

Install with:

```bash
pip install -r requirements.txt
