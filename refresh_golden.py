import csv
import subprocess
import sys
from pathlib import Path

INPUT_FILE = "regression_test.csv"
OUTPUT_DIR = "regression_output"
EXPECTED_L1 = "regression_test_expected_level1.csv"
EXPECTED_L2 = "regression_test_expected_level2_structure.md"

L1_OUTPUT = Path(OUTPUT_DIR) / "publication_counts.csv"
L2_OUTPUT = Path(OUTPUT_DIR) / "detailed_publications.md"

# ------------------------------------------------------------
# Extract structure markers from Level 2 output
# ------------------------------------------------------------
def extract_structure(md_file):
    markers = []
    with open(md_file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("# "): markers.append(line)
            if line.startswith("## Number of Publications"): markers.append("## Number of Publications:")
            if line.startswith("## Input Attributes"): markers.append("## Input Attributes")
            if line.startswith("## Recent"): markers.append("## Recent 20 Publications")
    return markers

# ------------------------------------------------------------
# Refresh Level 1 golden file
# ------------------------------------------------------------
def refresh_level1():
    print("Refreshing Level 1 golden file...")
    subprocess.run(
        [sys.executable, "get_counts.py", "--level", "1",
         "--input", INPUT_FILE, "--output_dir", OUTPUT_DIR],
        check=True
    )
    with open(L1_OUTPUT, newline="", encoding="utf-8") as src, \
         open(EXPECTED_L1, "w", newline="", encoding="utf-8") as dst:
        dst.write(src.read())
    print("Level 1 golden file updated.")

# ------------------------------------------------------------
# Refresh Level 2 golden structure file
# ------------------------------------------------------------
def refresh_level2():
    print("Refreshing Level 2 golden structure file...")
    subprocess.run(
        [sys.executable, "get_counts.py", "--level", "2",
         "--input", INPUT_FILE, "--output_dir", OUTPUT_DIR],
        check=True
    )
    markers = extract_structure(L2_OUTPUT)
    with open(EXPECTED_L2, "w", encoding="utf-8") as f:
        for m in markers:
            f.write(m + "\n\n")
    print("Level 2 golden structure updated.")

# ------------------------------------------------------------
# Main
# ------------------------------------------------------------
if __name__ == "__main__":
    refresh_level1()
    refresh_level2()
    print("\nGolden files refreshed.")
