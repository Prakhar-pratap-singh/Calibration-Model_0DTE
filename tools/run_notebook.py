"""Run a notebook top to bottom and save its outputs into the .ipynb, like Jupyter's "Run all".

Used because Jupyter is not installed in the build environment. Outputs are stored in standard nbformat 4
form (stream, execute_result, display_data with text/html, text/plain and image/png), so the saved notebook
opens with its results in Colab, PyCharm, VS Code, Jupyter and on GitHub.

Usage: python tools/run_notebook.py notebooks/<name>.ipynb [more notebooks ...]
"""
import ast
import base64
import contextlib
import io
import json
import os
import sys
import time
import traceback

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


class CellOutputs:
    """Collects the outputs of one cell in nbformat order."""

    def __init__(self):
        self.items = []
        self.buffer = io.StringIO()

    def flush_stream(self):
        text = self.buffer.getvalue()
        if text:
            self.items.append({"name": "stdout", "output_type": "stream", "text": text.splitlines(True)})
        self.buffer = io.StringIO()

    def add_rich(self, value, kind, count=None):
        self.flush_stream()
        data = {}
        html = getattr(value, "_repr_html_", None)
        if html is not None:
            try:
                rendered = html()
            except Exception:
                rendered = None
            if rendered:
                data["text/html"] = rendered.splitlines(True)
        data["text/plain"] = repr(value).splitlines(True)
        item = {"data": data, "metadata": {}, "output_type": kind}
        if kind == "execute_result":
            item["execution_count"] = count
        self.items.append(item)

    def add_figures(self):
        numbers = plt.get_fignums()
        if not numbers:
            return
        self.flush_stream()
        for number in numbers:
            figure = plt.figure(number)
            png = io.BytesIO()
            figure.savefig(png, format="png", dpi=110, bbox_inches="tight")
            encoded = base64.b64encode(png.getvalue()).decode("ascii")
            self.items.append({"data": {"image/png": encoded, "text/plain": ["<Figure>"]},
                               "metadata": {}, "output_type": "display_data"})
        plt.close("all")


def run(path):
    notebook = json.load(open(path))
    here = os.getcwd()
    folder = os.path.dirname(os.path.abspath(path))
    os.chdir(folder)
    namespace = {"__name__": "__main__"}
    count = 0
    started = time.time()
    current = {"outputs": None}

    def display(*values):
        for value in values:
            current["outputs"].add_rich(value, "display_data")

    namespace["display"] = display
    try:
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            count += 1
            source = "".join(cell["source"])
            kept = [line for line in source.splitlines() if not line.lstrip().startswith(("!", "%"))]
            code = "\n".join(kept)
            outputs = CellOutputs()
            current["outputs"] = outputs
            cell_start = time.time()
            tree = ast.parse(code)
            last_expr = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last_expr = ast.Expression(tree.body.pop().value)
            try:
                with contextlib.redirect_stdout(outputs.buffer), contextlib.redirect_stderr(outputs.buffer):
                    exec(compile(tree, f"<cell {index}>", "exec"), namespace)
                    if last_expr is not None:
                        value = eval(compile(last_expr, f"<cell {index}>", "eval"), namespace)
                        if value is not None:
                            outputs.add_rich(value, "execute_result", count)
            except Exception:
                outputs.flush_stream()
                trace = traceback.format_exc()
                outputs.items.append({"output_type": "error", "ename": "Error", "evalue": "see traceback",
                                      "traceback": trace.splitlines()})
                cell["outputs"] = outputs.items
                cell["execution_count"] = count
                print(f"FAILED in cell {index}:\n{trace}")
                raise
            outputs.add_figures()
            outputs.flush_stream()
            cell["outputs"] = outputs.items
            cell["execution_count"] = count
            elapsed = time.time() - cell_start
            if elapsed > 5:
                print(f"  cell {index}: {elapsed:.1f}s")
    finally:
        os.chdir(here)
        with open(path, "w") as handle:
            json.dump(notebook, handle, indent=1, ensure_ascii=False)
            handle.write("\n")
    total = time.time() - started
    print(f"ran {path}: {count} code cells in {total:.1f}s")


if __name__ == "__main__":
    for notebook_path in sys.argv[1:]:
        run(notebook_path)
