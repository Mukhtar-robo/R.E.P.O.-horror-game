import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.build_player import build_all_player_assets
from scripts.build_loot import build_all_loot_assets
from scripts.build_showcase import build_showcase_and_render


def main():
    print("=== Step 1: Building player & gear assets ===")
    build_all_player_assets(ROOT_DIR)
    print("=== Step 2: Building loot assets ===")
    build_all_loot_assets(ROOT_DIR)
    print("=== Step 3: Building showcase & rendering checks ===")
    build_showcase_and_render(ROOT_DIR)
    print("=== ALL DONE ===")


if __name__ == "__main__":
    main()
