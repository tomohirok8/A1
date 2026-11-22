from __future__ import annotations

from .params import TaxParams

# 均等割：市町村民税3,000円 + 都道府県民税1,000円 + 森林環境税1,000円（令和6年度〜）
PER_CAPITA_LEVY = 5000


def adjustment_credit(taxable: int, personal_diff: int, total_income: int) -> int:
    """調整控除（市民税3% + 県民税2%）。合計所得2,500万円超は対象外。"""
    if total_income > 25_000_000 or taxable <= 0:
        return 0
    if taxable <= 2_000_000:
        base = min(personal_diff, taxable)
    else:
        base = max(personal_diff - (taxable - 2_000_000), 50_000)
    return base * 5 // 100


def loan_credit_to_resident(remaining_credit: int, taxable: int, levy_after_adjustment: int, p: TaxParams) -> int:
    """所得税で引ききれなかった住宅ローン控除の住民税への繰越分。"""
    cap = min(taxable * p.loan_resident_pct // 100, p.loan_resident_cap)
    return max(min(remaining_credit, cap, levy_after_adjustment), 0)
