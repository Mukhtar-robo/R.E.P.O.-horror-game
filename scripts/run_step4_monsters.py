import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.build_monsters import build_all_monsters_and_orb


def main():
    build_all_monsters_and_orb(ROOT_DIR)


if __name__ == "__main__":
    main()
