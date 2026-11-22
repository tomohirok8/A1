from __future__ import annotations

from .params import TaxParams


def _special_income(salary: int):
    """令和8・9年分の特例（収入69.1万〜220万円未満）。該当しなければ None。"""
    if salary < 741_000:
        return 0
    if salary < 2_191_000:
        return salary - 740_000
    if salary < 2_193_000:
        return 1_451_000
    if salary < 2_196_000:
        return 1_453_000
    return 1_456_000


def salary_income(salary: int, p: TaxParams) -> int:
    if p.salary_low_special and 691_000 <= salary < 2_200_000:
        return _special_income(salary)
    for upper, pct, base in p.salary_brackets:
        if salary <= upper:
            return max(salary - (salary * pct // 100 + base), 0)
    raise AssertionError("unreachable")


def salary_deduction(salary: int, p: TaxParams) -> int:
    return salary - salary_income(salary, p)
