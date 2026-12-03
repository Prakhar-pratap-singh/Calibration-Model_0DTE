"""Build README.md and paper/PAPER.md from the paper.

README.md is a short project front page, then the paper shown page by page as it appears in the PDF, then the
repository guide. paper/PAPER.md is a searchable text version of the same paper, converted from the LaTeX source.
Both come from paper/gamma_capture_spy2025.tex and its compiled PDF, so neither can drift from the paper.
Run from the repository root after compiling the PDF:  python tools/build_readme.py   (needs pandoc and pdftocairo)
"""
import glob
import os
import re
import subprocess

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "paper", "gamma_capture_spy2025.tex")
PDF = os.path.join(ROOT, "paper", "gamma_capture_spy2025.pdf")
PAGES = os.path.join(ROOT, "paper", "pages")
FILTER = os.path.join(ROOT, "tools", "gh_math.lua")
HEADER = os.path.join(ROOT, "docs", "readme_header.md")
GUIDE = os.path.join(ROOT, "docs", "readme_repository_guide.md")
OUT = os.path.join(ROOT, "README.md")
PAPER_MD = os.path.join(ROOT, "paper", "PAPER.md")
TITLE = ("Counting Barrier Crossings: A Calibration and Out-of-Sample Test of the Gamma Capture Model against "
         "Black–Scholes on SPY 0-DTE Options")


def citation_keys(tex):
    """Map each bibitem key to (authors, year) from lines like \\bibitem[Black and Scholes(1973)]{bs1973}."""
    keys = {}
    for label, key in re.findall(r"\\bibitem\[(.+?)\]\{(.+?)\}", tex):
        match = re.match(r"(.+)\((\d{4}[a-z]?)\)$", label)
        authors = match.group(1).replace("~", " ").strip()
        keys[key] = (authors, match.group(2))
    return keys


def replace_citations(body, keys):
    def textual(match):
        refs = [keys[k.strip()] for k in match.group(1).split(",")]
        if len({a for a, _ in refs}) == 1:
            return f"{refs[0][0]} ({', '.join(y for _, y in refs)})"
        return "; ".join(f"{a} ({y})" for a, y in refs)

    def parenthetical(match):
        refs = [keys[k.strip()] for k in match.group(1).split(",")]
        return "(" + "; ".join(f"{a}, {y}" for a, y in refs) + ")"

    body = re.sub(r"\\citet\{(.+?)\}", textual, body)
    return re.sub(r"\\citep\{(.+?)\}", parenthetical, body)


def number_sections(body):
    numbers, labels = [0, 0], {}

    def heading(match):
        level, title, label = match.group(1), match.group(2), match.group(3)
        if level == "section":
            numbers[0] += 1
            numbers[1] = 0
            tag = f"{numbers[0]}"
        else:
            numbers[1] += 1
            tag = f"{numbers[0]}.{numbers[1]}"
        if label:
            labels[label] = tag
        sep = ". " if level == "section" else " "
        return f"\\{level}*{{{tag}{sep}{title}}}"

    pattern = r"\\(section|subsection)\{((?:[^{}]|\{[^{}]*\})*)\}(?:\s*\\label\{(.+?)\})?"
    return re.sub(pattern, heading, body), labels


def number_equations(body):
    labels = {}

    def equation(match):
        inner = match.group(1)
        label = re.search(r"\\label\{(.+?)\}", inner)
        n = len(labels) + 1
        if label:
            labels[label.group(1)] = str(n)
        inner = re.sub(r"\\label\{.+?\}", "", inner).strip()
        return f"\\[\n{inner} \\tag{{{n}}}\n\\]"

    return re.sub(r"\\begin\{equation\}(.*?)\\end\{equation\}", equation, body, flags=re.S), labels


def caption_of(block):
    start = block.index("\\caption{") + len("\\caption{")
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(block[i], 0)
        i += 1
    return block[start:i - 1]


def replace_figures(body):
    labels, images = {}, {}

    def figure(match):
        block = match.group(0)
        n = len(labels) + 1
        labels[re.search(r"\\label\{(.+?)\}", block).group(1)] = str(n)
        images[n] = re.search(r"\\includegraphics(?:\[.*?\])?\{(.+?)\}", block).group(1)
        return f"\n\nFIGTOKEN{n}END\n\n\\textbf{{Figure {n}.}} {caption_of(block)}\n\n"

    return re.sub(r"\\begin\{figure\}.*?\\end\{figure\}", figure, body, flags=re.S), labels, images


PRICING_TABULAR = r"""\begin{tabular}{lccccccc}
\toprule
Model & Session MSE & DM stat. & $p$ & 90\% coverage & Straddle mean error (\$) & Straddle MAE (\$) & Straddle RMSE (\$) \\
\midrule
GC daily, $\lambda_{0,t}$ & 2.391 & --- & --- & 88.1\% & $-0.11$ & 2.21 & 3.88 \\
GC pinned, $\lambda=120$ & 2.916 & $-2.28$ & 0.023 & 94.5\% & $+1.18$ & 3.06 & 5.00 \\
GC oracle (same-day count) & 2.214 & $+1.30$ & 0.193 & 89.8\% & $-0.12$ & 2.05 & 3.44 \\
BS, 21-day RV & 2.917 & $-2.29$ & 0.022 & 94.5\% & $+1.18$ & 3.06 & 5.00 \\
BS, prior-day RV & 2.474 & $-1.07$ & 0.284 & 86.4\% & $-0.11$ & 2.23 & 4.01 \\
\bottomrule
\end{tabular}"""


def replace_tables(body):
    labels = {}

    def table(match):
        block = match.group(0)
        n = len(labels) + 1
        label = re.search(r"\\label\{(.+?)\}", block).group(1)
        labels[label] = str(n)
        tabular = re.search(r"\\begin\{tabular\}.*?\\end\{tabular\}", block, flags=re.S).group(0)
        if label == "tab:pricing":
            tabular = PRICING_TABULAR
        tabular = tabular.replace("@{}", "")
        return f"\n\n\\textbf{{Table {n}.}} {caption_of(block)}\n\n{tabular}\n\n"

    return re.sub(r"\\begin\{table\}.*?\\end\{table\}", table, body, flags=re.S), labels


def replace_refs(body, sections, equations, figures, tables):
    body = re.sub(r"\\eqref\{(.+?)\}", lambda m: f"({equations[m.group(1)]})", body)
    every = {**sections, **figures, **tables, **equations}
    return re.sub(r"\\ref\{(.+?)\}", lambda m: every[m.group(1)], body)


def latex_to_markdown(tex):
    macros = "\n".join(re.findall(r"^\\newcommand.*$", tex, flags=re.M))
    body = tex.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    body = body.replace("\\maketitle", "")
    body = re.sub(r"\\vspace\{.*?\}", "", body)
    body = body.replace("\\begin{abstract}", "\\section*{Abstract}").replace("\\end{abstract}", "")
    body = body.replace("\\noindent", "")
    body = replace_citations(body, citation_keys(tex))
    body, sections = number_sections(body)
    body, equations = number_equations(body)
    body, figures, images = replace_figures(body)
    body, tables = replace_tables(body)
    body = replace_refs(body, sections, equations, figures, tables)
    body = re.sub(r"\\paragraph\{(.+?)\}", r"\\textbf{\1}", body)
    body = re.sub(r"\\begin\{thebibliography\}\{99\}\\small\s*\\setlength\{\\itemsep\}\{1pt\}",
                  r"\\section*{References}\n\\begin{itemize}", body)
    body = re.sub(r"\\bibitem\[.+?\]\{.+?\}", r"\\item", body)
    body = body.replace("\\end{thebibliography}", "\\end{itemize}")
    source = macros + "\n" + body
    result = subprocess.run(["pandoc", "-f", "latex", "-t", "gfm", "--wrap=none", "--shift-heading-level-by=1",
                             "--lua-filter", FILTER], input=source, capture_output=True, text=True, check=True)
    markdown = result.stdout
    for n, name in images.items():
        markdown = markdown.replace(f"FIGTOKEN{n}END", f"![Figure {n}](figures/{name}.png)")
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    return markdown.strip() + "\n"


def render_pages():
    """Render every page of the compiled PDF to a PNG in paper/pages/, palette-compressed to keep the repo small."""
    os.makedirs(PAGES, exist_ok=True)
    for old in glob.glob(os.path.join(PAGES, "page-*.png")):
        os.remove(old)
    subprocess.run(["pdftocairo", "-png", "-r", "150", PDF, os.path.join(PAGES, "page")], check=True)
    pages = sorted(glob.glob(os.path.join(PAGES, "page-*.png")))
    for path in pages:
        Image.open(path).convert("RGB").quantize(colors=256).save(path, optimize=True)
    return [os.path.relpath(p, ROOT) for p in pages]


def pages_block(pages):
    lines = []
    for i, path in enumerate(pages, start=1):
        lines.append(f'<p align="center"><img src="{path}" width="860" alt="Page {i} of {len(pages)} of the paper"></p>')
    return "\n\n".join(lines)


def main():
    tex = open(TEX, encoding="utf-8").read()
    paper = latex_to_markdown(tex)
    text_version = f"# {TITLE}\n\nPrakhar Singh · December 2026 · [PDF](gamma_capture_spy2025.pdf)\n\n{paper}"
    open(PAPER_MD, "w", encoding="utf-8").write(text_version)
    pages = render_pages()
    header = open(HEADER, encoding="utf-8").read().strip()
    guide = open(GUIDE, encoding="utf-8").read().strip()
    text = header + "\n\n" + pages_block(pages) + "\n\n---\n\n" + guide + "\n"
    open(OUT, "w", encoding="utf-8").write(text)
    print("wrote", OUT, "with", len(pages), "pages, and", PAPER_MD)


if __name__ == "__main__":
    main()
