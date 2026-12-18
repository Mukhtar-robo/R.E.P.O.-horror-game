import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.build_furniture import build_all_furniture
from scripts.build_props import build_all_props


def main():
    print("=== Building Step 2 Furniture ===")
    build_all_furniture(ROOT_DIR)
    print("=== Building Step 2 Props (Van, Extraction Station, Doors) ===")
    build_all_props(ROOT_DIR)
    print("=== STEP 2 BLENDER ASSETS DONE ===")


if __name__ == "__main__":
    main()
