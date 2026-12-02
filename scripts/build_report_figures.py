"""Строит рисунки для block2-recsys.pdf из измеренных артефактов.

Числа берутся из test_*.json, а не вводятся вручную: рисунок должен
совпадать с таблицей отчёта.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT.parent / "recsys-ecommerce" / "artifacts" / "block2" / "run-20261126"
OUT = ROOT / "docs" / "reports" / "figures"


def load(name: str) -> dict:
    return json.loads((RUN / name).read_text())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    onetrans = load("test_onetrans.json")
    hybrid = load("test_hybrid.json")
    values = [float(onetrans["metrics"]["ndcg@10"]), float(hybrid["metrics"]["ndcg@10"])]
    labels = ["OneTrans\n(адаптация 2025)", "hybrid_rrf\n(блок 1)"]
    users, items = onetrans["users_evaluated"], onetrans["catalog_items"]

    figure, axis = plt.subplots(figsize=(6.2, 3.4), dpi=200)
    bars = axis.bar(labels, values, color=["#c0504d", "#4f81bd"], width=0.55)
    for bar, value in zip(bars, values, strict=True):
        axis.annotate(
            f"{value:.6f}",
            (bar.get_x() + bar.get_width() / 2, value),
            ha="center",
            va="bottom",
            fontsize=10,
            xytext=(0, 3),
            textcoords="offset points",
        )
    axis.set_ylabel("NDCG@10")
    axis.set_title(
        f"NDCG@10 на общем test protocol\n{users} пользователей, {items} товаров",
        fontsize=11,
    )
    axis.set_ylim(0, max(values) * 1.22)
    axis.grid(axis="y", linestyle=":", alpha=0.5)
    axis.set_axisbelow(True)
    figure.tight_layout()
    target = OUT / "ndcg-comparison.png"
    figure.savefig(target)
    print(target)


if __name__ == "__main__":
    main()
