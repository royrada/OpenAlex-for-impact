import csv
import subprocess
import sys
from pathlib import Path

INPUT_FILE = "regression_test.csv"
EXPECTED_L1 = "regression_test_expected_level1.csv"
EXPECTED_L2 = "regression_test_expected_level2_structure.md"
OUTPUT_DIR = "regression_output"
L1_OUTPUT = Path(OUTPUT_DIR) / "publication_counts.csv"
L2_OUTPUT = Path(OUTPUT_DIR) / "detailed_publications.md"

def compare_csv(file1, file2):
    with open(file1, newline="", encoding="utf-8") as f1, \
         open(file2, newline="", encoding="utf-8") as f2:
        return list(csv.reader(f1)) == list(csv.reader(f2))

def check_level2_structure(output_file, expected_file):
    with open(output_file, encoding="utf-8") as f1, \
         open(expected_file, encoding="utf-8") as f2:
        out = f1.read().splitlines()
        exp = f2.read().splitlines()

    exp_idx = 0
    for line in out:
        if exp_idx < len(exp) and exp[exp_idx] in line:
            exp_idx += 1
    return exp_idx == len(exp)

def test_level1():
    print("\n=== Running Level 1 Regression Test ===")
    subprocess.run(
        [sys.executable, "get_counts.py", "--level", "1",
         "--input", INPUT_FILE, "--output_dir", OUTPUT_DIR],
        check=True
    )
    if compare_csv(L1_OUTPUT, EXPECTED_L1):
        print("Level 1: PASS")
        return True
    print("Level 1: FAIL")
    return False

def test_level2():
    print("\n=== Running Level 2 Regression Test ===")
    subprocess.run(
        [sys.executable, "get_counts.py", "--level", "2",
         "--input", INPUT_FILE, "--output_dir", OUTPUT_DIR],
        check=True
    )
    if check_level2_structure(L2_OUTPUT, EXPECTED_L2):
        print("Level 2: PASS")
        return True
    print("Level 2: FAIL")
    return False

if __name__ == "__main__":
    print("Starting regression tests...")
    l1 = test_level1()
    l2 = test_level2()
    print("\n=== SUMMARY ===")
    print(f"Level 1: {'PASS' if l1 else 'FAIL'}")
    print(f"Level 2: {'PASS' if l2 else 'FAIL'}")
