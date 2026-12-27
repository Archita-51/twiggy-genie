
import json
from pathlib import Path

# Find the project's data folder
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# Load competition datasets
restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")
