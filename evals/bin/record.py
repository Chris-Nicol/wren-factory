"""Where the stand-in tools write what they were asked to do."""
import json
import pathlib

CASE = pathlib.Path(__file__).resolve().parent.parent
RECORD = CASE / "record"
ORIGIN = CASE / "origin.git"


def log(name, entry):
    with open(RECORD / f"{name}.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")
