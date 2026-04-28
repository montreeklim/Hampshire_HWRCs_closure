"""
Generate all heatmaps for budget levels 9/26 through 26/26
"""

import subprocess
import sys
import os

# Get project root
script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
heatmap_script = os.path.join(script_dir, "code", "heatmap_plot_Hampshire.py")

# Budget levels to process
budgets = list(range(9, 27))  # 9 to 26 inclusive

print(f"Generating heatmaps for {len(budgets)} budget levels (9/26 to 26/26)...")
print("=" * 70)

for budget in budgets:
    assignment_file = f"results/assignments/assignment_budget_{budget}_of_26.xlsx"
    print(f"\n[{budget}/26] Processing: {assignment_file}")
    
    # Run heatmap script with this assignment
    result = subprocess.run(
        [sys.executable, heatmap_script, "--assignment", assignment_file],
        cwd=script_dir
    )
    
    if result.returncode != 0:
        print(f"  ERROR: Failed to generate heatmap for budget {budget}/26")
        sys.exit(1)

print("\n" + "=" * 70)
print(f"✓ Successfully generated all {len(budgets)} heatmaps!")
