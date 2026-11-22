from __future__ import annotations

from typing import Tuple

from .params import TaxParams


def floor_thousand(amount: int) -> int:
    return max(amount, 0) // 1000 * 1000


def income_tax_bracket(taxable: int, p: TaxParams) -> Tuple[int, int]:
    """(税率%, 速算表の控除額)。課税所得0でも最低税率を返す。"""
    for upper, pct, sub in p.income_tax_brackets:
        if taxable <= upper:
            return pct, sub
    raise AssertionError("unreachable")


def income_tax_base(taxable: int, p: TaxParams) -> int:
    pct, sub = income_tax_bracket(taxable, p)
    return taxable * pct // 100 - sub
