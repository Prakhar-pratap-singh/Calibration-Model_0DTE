"""Check notebooks and Python modules against the roadmap's notebook rules.

Rule 1 (notebooks only): at most one function definition per code cell.
Rule 2: no function call nested inside another call's arguments. Method chaining such as
        frame.groupby(key).size() is allowed, as in the roadmap's own examples.
Every code cell or module must also compile.

Usage: python tools/check_coding_rules.py notebooks/*.ipynb src/gclib.py
Exit code 1 if anything fails.
"""
import ast
import json
import sys


def nested_calls(tree):
    problems = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        arguments = list(node.args) + [keyword.value for keyword in node.keywords]
        found = False
        for argument in arguments:
            for inner in ast.walk(argument):
                if isinstance(inner, ast.Call):
                    found = True
                    break
            if found:
                break
        if found:
            text = ast.unparse(node)
            problems.append((node.lineno, text[:110]))
    return problems


def check_source(label, source, one_def_rule):
    failures = 0
    lines = [line for line in source.splitlines() if not line.lstrip().startswith(("!", "%"))]
    cleaned = "\n".join(lines)
    try:
        tree = ast.parse(cleaned)
    except SyntaxError as err:
        print(f"{label}: SYNTAX ERROR {err}")
        return 1
    if one_def_rule:
        definitions = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if len(definitions) > 1:
            print(f"{label}: {len(definitions)} function definitions in one cell")
            failures += 1
    for lineno, text in nested_calls(tree):
        print(f"{label} line {lineno}: nested call -> {text}")
        failures += 1
    return failures


def check_path(path):
    failures = 0
    if path.endswith(".ipynb"):
        notebook = json.load(open(path))
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell["source"])
            failures += check_source(f"{path} cell {index}", source, True)
    else:
        source = open(path).read()
        failures += check_source(path, source, False)
    print(f"{path}: {failures} problem(s)")
    return failures


if __name__ == "__main__":
    total = 0
    for item in sys.argv[1:]:
        total += check_path(item)
    sys.exit(1 if total else 0)
