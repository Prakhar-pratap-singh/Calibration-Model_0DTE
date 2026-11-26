"""Build the study notebooks from src/gclib.py.

Each notebook spec (tools/nbspec/*.py) lists markdown, code and the gclib functions it needs. Every function is
copied into its own cell, so the notebooks are self-contained (Colab, PyCharm, Jupyter) while there is still only
one source of truth for the code, which the unit tests in tests/ exercise.
"""
import ast
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB_PATH = os.path.join(ROOT, "src", "gclib.py")
REPO_URL = "https://github.com/Prakhar-pratap-singh/gamma-capture-calibration.git"


def library_sources():
    source = open(LIB_PATH).read()
    tree = ast.parse(source)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            found[node.name] = ast.get_source_segment(source, node)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found[target.id] = ast.get_source_segment(source, node)
    return found


SETUP_IMPORTS = r'''
import os
import sys
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from scipy import stats

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)
pd.set_option("display.width", 170)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 60)
pd.set_option("display.float_format", "{:,.4f}".format)
'''

SETUP_PATHS = r'''
# Where the repository lives. In Colab the notebook clones it (data included); in PyCharm or Jupyter it uses the
# folder this notebook sits in.
REPO_URL = "__REPO_URL__"
IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    ROOT = Path("/content/gamma-capture-calibration")
    if not ROOT.exists():
        clone_status = os.system(f"git clone --depth 1 {REPO_URL} {ROOT}")
        print(f"git clone exit code: {clone_status}")
else:
    here = Path.cwd()
    ROOT = here.parent if here.name == "notebooks" else here

DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
for folder in [DATA_PROCESSED, OUTPUTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)
print(f"Repository root: {ROOT}")
'''


class Notebook:
    def __init__(self, name):
        self.name = name
        self.cells = []
        self.library = library_sources()

    def md(self, text):
        self.cells.append(("markdown", text.strip("\n")))

    def code(self, text):
        self.cells.append(("code", text.strip("\n")))

    def setup(self):
        self.code(SETUP_IMPORTS)
        paths = SETUP_PATHS.replace("__REPO_URL__", REPO_URL)
        self.code(paths)

    def fn(self, *names):
        """One cell per gclib function or constant, in the order given."""
        for name in names:
            if name not in self.library:
                raise KeyError(f"{name} is not in gclib.py")
            self.code(self.library[name])

    def save(self):
        cells = []
        for kind, text in self.cells:
            lines = text.split("\n")
            source = [line + "\n" for line in lines[:-1]] + [lines[-1]]
            cell = {"cell_type": kind, "metadata": {}, "source": source}
            if kind == "code":
                cell["execution_count"] = None
                cell["outputs"] = []
            cells.append(cell)
        notebook = {"cells": cells,
                    "metadata": {"colab": {"provenance": [], "toc_visible": True},
                                 "kernelspec": {"display_name": "Python 3", "language": "python",
                                                "name": "python3"},
                                 "language_info": {"name": "python"}},
                    "nbformat": 4, "nbformat_minor": 0}
        path = os.path.join(ROOT, "notebooks", f"{self.name}.ipynb")
        with open(path, "w") as handle:
            json.dump(notebook, handle, indent=1, ensure_ascii=False)
            handle.write("\n")
        n_code = sum(1 for kind, _ in self.cells if kind == "code")
        print(f"built {path}: {len(self.cells)} cells ({n_code} code)")
        return path
