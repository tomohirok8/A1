from __future__ import annotations

from decimal import Decimal
from typing import Optional, Sequence, Tuple

from .params import Schedule, TaxParams
from .salary import salary_income


def _lookup(table: Sequence[Tuple[float, int]], income: int) -> int:
    for upper, amount in table:
        if income <= upper:
            return amount
    raise AssertionError("unreachable")


def basic_deduction_it(total_income: int, p: TaxParams) -> int:
    return _lookup(p.basic_it, total_income)


def basic_deduction_res(total_income: int, p: TaxParams) -> int:
    return _lookup(p.basic_res, total_income)


def _income_band(total_income: int) -> Optional[int]:
    if total_income <= 9_000_000:
        return 0
    if total_income <= 9_500_000:
        return 1
    if total_income <= 10_000_000:
        return 2
    return None


def spouse_deduction(
    kind: str,
    taxpayer_income: int,
    spouse_salary: Optional[int],
    spouse_senior: bool,
    p: TaxParams,
) -> int:
    """配偶者控除または配偶者特別控除。kind は "it"（所得税）か "res"（住民税）。"""
    band = _income_band(taxpayer_income)
    if spouse_salary is None or band is None:
        return 0
    spouse_income = salary_income(spouse_salary, p)
    if spouse_income <= p.spouse_income_limit:
        general, senior = p.spouse_deduction[kind]
        return (senior if spouse_senior else general)[band]
    for upper, amounts in p.spouse_special[kind]:
        if spouse_income <= upper:
            return amounts[band]
    return 0


def dependent_deduction(kind: str, general: int, specific: int, senior: int, p: TaxParams) -> int:
    g, s, o = p.dependent[kind]
    return general * g + specific * s + senior * o


def medical_deduction(paid: int, reimbursed: int, total_income: int, p: TaxParams) -> int:
    floor = min(p.medical_floor, total_income * p.medical_income_pct // 100)
    return min(max(paid - reimbursed - floor, 0), p.medical_cap)


def self_medication_deduction(paid: int, reimbursed: int, p: TaxParams) -> int:
    return min(max(paid - reimbursed - p.self_med_floor, 0), p.self_med_cap)


def income_adjustment_deduction(salary: int, eligible: bool) -> int:
    """所得金額調整控除：給与収入850万円超で、特別障害者または23歳未満の扶養親族がいる場合。"""
    if not eligible or salary <= 8_500_000:
        return 0
    return -(-(min(salary, 10_000_000) - 8_500_000) // 10)  # 1円未満は切り上げ


def housing_loan_credit(balance: int, limit: int, rate_pct: float) -> int:
    # 0.7 のような小数の誤差を避けるため Decimal で掛ける（円未満は切り捨て）
    return int(Decimal(min(balance, limit)) * Decimal(str(rate_pct)) / 100)


def schedule_amount(premium: int, schedule: Schedule) -> int:
    if premium <= 0:
        return 0
    for upper, divisor, add in schedule.tiers:
        if premium <= upper:
            return -(-premium // divisor) + add
    return schedule.cap


def _combine(new: int, old: int, new_s: Schedule, old_s: Schedule, combined_cap: int) -> int:
    """新旧契約の両方がある区分：旧契約のみで計算した額と、新旧合算額（上限あり）の大きい方。"""
    old_only = schedule_amount(old, old_s)
    both = min(schedule_amount(new, new_s) + old_only, combined_cap)
    return max(old_only, both)


def life_insurance_deduction(
    kind: str,
    general_new: int,
    general_old: int,
    care: int,
    annuity_new: int,
    annuity_old: int,
    young_dependent: bool,
    p: TaxParams,
) -> int:
    if kind == "it":
        new_s, old_s, total_cap = p.life_it_new, p.life_it_old, p.life_total_cap_it
        general_new_s = p.life_it_new_young if (young_dependent and p.life_young_special) else new_s
    else:
        new_s, old_s, total_cap = p.life_res_new, p.life_res_old, p.life_total_cap_res
        general_new_s = new_s
    general = _combine(general_new, general_old, general_new_s, old_s, general_new_s.cap)
    annuity = _combine(annuity_new, annuity_old, new_s, old_s, new_s.cap)
    return min(general + schedule_amount(care, new_s) + annuity, total_cap)


def earthquake_deduction(kind: str, premium: int, old_long: int, p: TaxParams) -> int:
    if kind == "it":
        return min(min(premium, p.quake_it_cap) + schedule_amount(old_long, p.quake_old_it), p.quake_it_cap)
    return min(min(premium // 2, p.quake_res_cap) + schedule_amount(old_long, p.quake_old_res), p.quake_res_cap)
