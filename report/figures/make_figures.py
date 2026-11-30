"""Draws the report figures (vector PDF + PNG).   python3 report/figures/make_figures.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).resolve().parent
plt.rcParams["font.family"] = "DejaVu Sans"


def box(ax, x, y, w, h, text, fc="#FFFFFF", ec="#444444", fs=6.3, lw=0.8, bold=False, r=0.8, align="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2 if align == "center" else x + 1, y + h / 2, text, ha=align, va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def group(ax, x, y, w, h, title, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=1.1))
    ax.text(x + w / 2, y + h - 1.6, title, ha="center", va="center", fontsize=6.8, fontweight="bold", color=ec)


def arrow(ax, p, q, color="#555555", style="-", rad=0.0, lw=0.9, label=None, lpos=None, lcolor=None, fs=5.6):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, color=color, lw=lw, linestyle=style,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))
    if label:
        ax.text(*(lpos or ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)), label, fontsize=fs, ha="center", va="center",
                color=lcolor or color, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def fig1():
    fig, ax = plt.subplots(figsize=(7.1, 3.55))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")

    box(ax, 0.5, 43, 17, 6, "Staff engineer (human)\nnotes · plan approval\nfailed packages", fc="#F2F2F2", fs=5.9)
    box(ax, 22, 43, 77.5, 6, "Orchestrator  (deterministic, no LLM in control flow)\n"
        "waves · git worktree per package · retries · merges into main only on green · module gates · ledger · resume",
        fc="#FFF2CC", ec="#B8860B", lw=1.4, fs=6.4)
    arrow(ax, (17.6, 46), (21.9, 46), lw=0.8)
    arrow(ax, (21.9, 46), (17.6, 46), lw=0.8)

    gy, gh = 15, 26
    cols = [
        (0.5, 18, "Knowledge Extractor", "static, no LLM", "#E8F1FB", "#4A78B0",
         ["Phase 0 analyser\nparse · PIC layout\ncall + data flow", "Hazard scanner\n21 semantic gaps\n27 mapping rules", "Context packs\nbudgeted slices"]),
        (21, 16.5, "Planner", "agent review + ordering", "#EAF5E6", "#5B9A4A",
         ["Architecture planner\ngraph + Louvain draft,\nagent review (LLM)", "Ordering\nwork packages · lanes\nleaf-first waves"]),
        (39.5, 21.5, "Generators", "LLM · parallel · isolated worktrees", "#FDEBDD", "#C8743A",
         ["Engineer agent\nreads brief + KB + COBOL,\nwrites Java, builds, submits,\nrepairs from counterexamples",
          "QA agent  (tests lane)\nwrites Ports + tests\nbefore the code exists"]),
        (63.5, 22, "Validators", "independent of the generator", "#F6E6F3", "#9A4A8C",
         ["Verifier gate (no LLM)\nT0 build + static\nT1 differential vs GnuCOBOL\nT2 exhaustive / JBMC · T3 contracts",
          "QA-test gate (tests lane)\nModule gate · Reviewer (advisory)"]),
        (88, 11.5, "Librarian", "no LLM", "#EDEDED", "#777777",
         ["Curator\nevidence-checked\nagent findings\nfold into the\nKB overlay"]),
    ]
    for x, w, title, sub, fc, ec, items in cols:
        group(ax, x, gy, w, gh, title, fc, ec)
        ax.text(x + w / 2, gy + gh - 3.7, sub, ha="center", va="center", fontsize=5.2, color=ec, style="italic")
        n = len(items)
        top = gy + gh - 5.6
        avail = top - (gy + 1.0)
        ih = (avail - (n - 1) * 1.2) / n
        for i, t in enumerate(items):
            yy = top - (i + 1) * ih - i * 1.2
            box(ax, x + 0.9, yy, w - 1.8, ih, t, fs=5.4 if w < 20 else 5.6)
        arrow(ax, (x + w / 2, 42.9), (x + w / 2, gy + gh + 0.1), lw=0.6, color="#B8860B")

    my = gy + 10
    arrow(ax, (18.55, my), (20.95, my), lw=1.0)
    arrow(ax, (37.55, my), (39.45, my), lw=1.0)
    arrow(ax, (61.05, my + 3.5), (63.45, my + 3.5), lw=1.0)
    # counterexample feedback (dashed red) bowing below the groups
    arrow(ax, (68, gy), (50, gy), color="#B22222", style="--", rad=-0.45, lw=1.0)
    ax.text(59, gy - 5.6, "submit snapshot → verdict; red verdict returns the\ncounterexample (inputs, expected vs actual)", fontsize=5.4,
            color="#B22222", ha="center", va="center")
    # curated overlay back to the extractor
    arrow(ax, (94, gy), (9.5, gy), color="#777777", style="--", rad=-0.2, lw=0.9)
    ax.text(51, 6.2, "curated KB overlay → briefs of later packages", fontsize=5.5, color="#555555", ha="center", va="center",
            bbox=dict(fc="white", ec="none", pad=0.6))

    box(ax, 0.5, 0.2, 99, 3.2, "Tools: GnuCOBOL 3.2 oracle · Docker sandbox, no network · JBMC · OpenJML · cobolrt decimal runtime · JDK 17 · git",
        fc="#F7F7F7", ec="#999999", fs=5.9, r=0.6)
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(OUT / "fig1_architecture.pdf")
    fig.savefig(OUT / "fig1_architecture.png", dpi=220)
    plt.close(fig)


def fig2():
    """Per-package lifecycle: lane decision, verified loop, tests loop."""
    fig, ax = plt.subplots(figsize=(3.45, 3.3))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 96)
    ax.axis("off")
    box(ax, 22, 87, 56, 8, "Work package (program + callees)\nbrief: source · KB facts · hazards", fs=5.8, fc="#FFF2CC", ec="#B8860B")
    box(ax, 28, 74, 44, 7, "Can the verifier run it\nagainst GnuCOBOL?", fs=5.8, fc="#FFFFFF", r=2.5)
    arrow(ax, (50, 87), (50, 81.1))
    group(ax, 1, 16, 47, 54, "Verified lane", "#F6E6F3", "#9A4A8C")
    ax.text(24.5, 62.6, "programs the verifier can run", ha="center", fontsize=4.9, color="#9A4A8C", style="italic")
    box(ax, 4, 49, 34, 9, "Engineer writes Java\n(build, then submit)", fs=5.5)
    box(ax, 4, 33, 34, 11, "Gate: T0 build/static\nT1 differential vs GnuCOBOL\nT2 proofs · T3 contracts", fs=5.0)
    box(ax, 4, 19, 34, 9, "green → merge to main\nred → counterexample", fs=5.4)
    arrow(ax, (21, 49), (21, 44.1)); arrow(ax, (21, 33), (21, 28.1))
    arrow(ax, (38.1, 23.5), (38.1, 53.5), color="#B22222", style="--", rad=0.55, lw=0.9)
    group(ax, 52, 16, 47, 54, "Tests lane", "#E8F1FB", "#4A78B0")
    ax.text(75.5, 62.6, "SQL · CICS · VSAM · SORT · external calls", ha="center", fontsize=4.9, color="#4A78B0", style="italic")
    box(ax, 55, 49, 34, 9, "QA agent writes Ports +\ntests first (from COBOL)", fs=5.3)
    box(ax, 55, 33, 34, 11, "Engineer implements\nagainst Ports; may not\nedit QA's tests", fs=5.2)
    box(ax, 55, 19, 34, 9, "Gate: run QA's tests\n→ merge to main on pass", fs=5.3)
    arrow(ax, (72, 49), (72, 44.1)); arrow(ax, (72, 33), (72, 28.1))
    arrow(ax, (89.1, 23.5), (89.1, 38.5), color="#B22222", style="--", rad=0.7, lw=0.9)
    arrow(ax, (40, 74), (24.5, 70.1)); arrow(ax, (60, 74), (75.5, 70.1))
    ax.text(29, 72.9, "yes", fontsize=5.4, ha="center"); ax.text(70.5, 72.9, "no", fontsize=5.4, ha="center")
    box(ax, 8, 2.5, 84, 9, "Module gate (verified lane) · curator folds findings into the KB at wave\nboundaries · a failed package keeps its branch; its dependants are\nblocked, not guessed",
        fs=5.1, fc="#EDEDED", ec="#777777", r=0.8)
    arrow(ax, (24.5, 19), (35, 11.6)); arrow(ax, (75.5, 19), (65, 11.6))
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(OUT / "fig2_lanes.pdf")
    fig.savefig(OUT / "fig2_lanes.png", dpi=240)
    plt.close(fig)


if __name__ == "__main__":
    fig1()
    fig2()
    print("figures written to", OUT)
