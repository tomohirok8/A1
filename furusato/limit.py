"""ふるさと納税の控除上限額（自己負担2,000円で済む寄付額の目安）。"""
from __future__ import annotations

from decimal import Decimal

from .deductions import (
    basic_deduction_it,
    basic_deduction_res,
    dependent_deduction,
    earthquake_deduction,
    housing_loan_credit,
    income_adjustment_deduction,
    life_insurance_deduction,
    medical_deduction,
    self_medication_deduction,
    spouse_deduction,
)
from .income_tax import floor_thousand, income_tax_base, income_tax_bracket
from .models import MEDICAL_DEDUCTION, SELF_MEDICATION, Inputs, Result
from .params import PARAMS_BY_YEAR, params_year
from .resident_tax import PER_CAPITA_LEVY, adjustment_credit, loan_credit_to_resident
from .salary import salary_deduction, salary_income

SELF_BURDEN = 2000
RECONSTRUCTION_FACTOR = 1.021


def _capped(value: int, cap: int, label: str, r: Result) -> int:
    if value > cap:
        r.warnings.append(f"{label}は上限{cap:,}円のため、入力額{value:,}円を{cap:,}円として計算しました。")
        return cap
    return value


def _apply_donation(inp: Inputs, r: Result, p, exact_it: int, income: int, after_adjustment: int) -> None:
    """実際の寄付額 inp.donated を反映した所得税・住民税（寄附金控除と寄附金税額控除）。"""
    d = inp.donated
    r.donated = d
    r.remaining_limit = max(r.donation_limit - d, 0)
    r.over_limit = max(d - r.donation_limit, 0) if d > SELF_BURDEN else 0

    # 所得税：寄附金控除（所得控除。総所得金額等の40%まで）
    r.donation_deduction_it = max(min(d, income * 40 // 100) - SELF_BURDEN, 0)
    r.taxable_it_after = floor_thousand(exact_it - r.donation_deduction_it)
    r.marginal_rate_pct_after, _ = income_tax_bracket(r.taxable_it_after, p)
    base_after = income_tax_base(r.taxable_it_after, p)
    credit_it_after = min(r.loan_credit, base_after)
    after_credit = base_after - credit_it_after
    r.income_tax_after = after_credit + after_credit * p.reconstruction_permille // 1000

    # 住民税：基本分（総所得金額等の30%まで）と特例分（所得割の2割まで）の税額控除
    rate = r.resident_rate_pct / 100
    r.donation_basic_res = int(max(min(d, income * 30 // 100) - SELF_BURDEN, 0) * rate)
    special_rate = 1 - rate - r.marginal_rate_pct_after / 100 * RECONSTRUCTION_FACTOR
    r.donation_special_res = min(
        int(max(d - SELF_BURDEN, 0) * max(special_rate, 0)), after_adjustment * 20 // 100
    )
    levy = max(after_adjustment - r.donation_basic_res - r.donation_special_res, 0)
    r.loan_credit_res_after = loan_credit_to_resident(
        r.loan_credit - credit_it_after, r.taxable_res, levy, p
    )
    r.resident_levy_after_donation = max(levy - r.loan_credit_res_after, 0) // 100 * 100
    r.resident_tax_after = r.resident_levy_after_donation + r.resident_per_capita

    r.income_tax_reduction = r.income_tax - r.income_tax_after
    r.resident_tax_reduction = r.resident_tax - r.resident_tax_after
    r.actual_burden = d - r.income_tax_reduction - r.resident_tax_reduction if d > 0 else 0
    if r.over_limit:
        r.warnings.append(
            f"寄付額が上限額を{r.over_limit:,}円超えています。超えた分は控除されず自己負担になります。"
        )


def calculate(inp: Inputs) -> Result:
    base_year = params_year(inp.year)
    p = PARAMS_BY_YEAR[base_year]
    r = Result()
    if base_year != inp.year:
        r.warnings.append(
            f"{inp.year}年分の税制には未対応のため、{base_year}年分の税率・控除額で計算した仮の金額です。"
        )

    r.salary_deduction = salary_deduction(inp.salary, p)
    r.salary_income = salary_income(inp.salary, p)
    # 本人の扶養親族に23歳未満（0〜22歳）がいる、または特別障害者がいる場合に給与所得から引く
    has_young_dependent = inp.dependents_young + inp.dependents_teen + inp.dependents_specific > 0
    r.income_adjustment = income_adjustment_deduction(
        inp.salary, has_young_dependent or inp.special_disabled_household
    )
    income = r.salary_income - r.income_adjustment
    r.total_income = income
    r.social_insurance = (
        inp.social_insurance
        if inp.social_insurance is not None
        else inp.salary * p.social_insurance_pct // 100
    )

    r.basic_it = basic_deduction_it(income, p)
    r.basic_res = basic_deduction_res(income, p)
    r.spouse_it = spouse_deduction("it", income, inp.spouse_salary, inp.spouse_senior, p)
    r.spouse_res = spouse_deduction("res", income, inp.spouse_salary, inp.spouse_senior, p)
    counts = (inp.dependents_teen + inp.dependents_general, inp.dependents_specific, inp.dependents_senior)
    r.dependents_it = dependent_deduction("it", *counts, p)
    r.dependents_res = dependent_deduction("res", *counts, p)

    if inp.medical_mode == MEDICAL_DEDUCTION:
        r.medical = medical_deduction(inp.medical_paid, inp.medical_reimbursed, income, p)
    elif inp.medical_mode == SELF_MEDICATION:
        if inp.health_checkup_done:
            r.medical = self_medication_deduction(inp.medical_paid, inp.medical_reimbursed, p)
        else:
            r.warnings.append(
                "セルフメディケーション税制は健康診断などの受診が要件のため、控除を0円として計算しました。"
            )

    # 23歳未満の扶養親族（0〜22歳）が本人または配偶者にいると、一般生命保険料控除（新契約）の上限が6万円になる
    young_dependent = (
        inp.dependents_young + inp.dependents_teen + inp.dependents_specific > 0
        or (inp.spouse_salary is not None and inp.spouse_young_dependent)
    )
    life_args = (
        inp.life_general_new, inp.life_general_old, inp.life_care,
        inp.life_annuity_new, inp.life_annuity_old, young_dependent,
    )
    r.life_it = life_insurance_deduction("it", *life_args, p)
    r.life_res = life_insurance_deduction("res", *life_args, p)
    r.quake_it = earthquake_deduction("it", inp.quake_premium, inp.quake_old_long, p)
    r.quake_res = earthquake_deduction("res", inp.quake_premium, inp.quake_old_long, p)

    if inp.res_life_deduction is not None:
        r.life_res = _capped(inp.res_life_deduction, p.life_total_cap_res, "生命保険料控除（住民税）", r)
    if inp.res_quake_deduction is not None:
        r.quake_res = _capped(inp.res_quake_deduction, p.quake_res_cap, "地震保険料控除（住民税）", r)
    r.resident_social_insurance = (
        inp.res_social_insurance if inp.res_social_insurance is not None else r.social_insurance
    )

    common_it = r.social_insurance + r.medical + r.life_it + r.quake_it
    common_res = r.resident_social_insurance + r.medical + r.life_res + r.quake_res

    # 所得税
    exact_it = income - common_it - r.basic_it - r.spouse_it - r.dependents_it
    r.taxable_it = floor_thousand(exact_it)
    r.marginal_rate_pct, _ = income_tax_bracket(r.taxable_it, p)
    r.income_tax_base = income_tax_base(r.taxable_it, p)

    r.loan_credit = housing_loan_credit(inp.loan_balance, inp.loan_limit, inp.loan_rate_pct)
    r.loan_credit_it = min(r.loan_credit, r.income_tax_base)
    after_credit = r.income_tax_base - r.loan_credit_it
    r.reconstruction_tax = after_credit * p.reconstruction_permille // 1000
    r.income_tax = after_credit + r.reconstruction_tax

    # 住民税（所得割）
    r.taxable_res = floor_thousand(income - common_res - r.basic_res - r.spouse_res - r.dependents_res)
    r.resident_rate_pct = round(inp.pref_rate_pct + inp.city_rate_pct, 6)
    r.resident_levy_gross = int(Decimal(r.taxable_res) * Decimal(str(r.resident_rate_pct)) / 100)
    personal_diff = (
        p.adjustment_basic_diff
        + (r.spouse_it - r.spouse_res)
        + (r.dependents_it - r.dependents_res)
    )
    r.adjustment = adjustment_credit(r.taxable_res, personal_diff, income)
    after_adjustment = max(r.resident_levy_gross - r.adjustment, 0)
    r.loan_credit_res = loan_credit_to_resident(
        r.loan_credit - r.loan_credit_it, r.taxable_res, after_adjustment, p
    )
    # 特例控除の上限（所得割の2割）の基準は、調整控除後・住宅ローン控除など税額控除前の所得割額
    r.resident_levy = after_adjustment // 100 * 100
    r.resident_levy_after_credit = max(after_adjustment - r.loan_credit_res, 0) // 100 * 100
    r.resident_per_capita = PER_CAPITA_LEVY
    r.resident_tax = r.resident_levy_after_credit + r.resident_per_capita

    if r.resident_levy > 0:
        # 特例控除の割合 = 100% − 住民税の所得割の税率 − 所得税率×1.021
        denominator = 1 - r.resident_rate_pct / 100 - r.marginal_rate_pct / 100 * RECONSTRUCTION_FACTOR
        r.donation_limit = int(r.resident_levy * 0.2 / denominator + SELF_BURDEN)

    _apply_donation(inp, r, p, exact_it, income, after_adjustment)

    # 住宅ローン控除で所得税が尽きていると、寄付による所得税の軽減分が還付されない
    if r.loan_credit > 0 and r.donation_limit > SELF_BURDEN:
        donation_deduction = r.donation_limit - SELF_BURDEN
        taxable_after = floor_thousand(exact_it - donation_deduction)
        expected = r.income_tax_base - income_tax_base(taxable_after, p)
        realized = max(r.income_tax_base - r.loan_credit, 0) - max(
            income_tax_base(taxable_after, p) - r.loan_credit, 0
        )
        r.income_tax_shortfall = int((expected - realized) * RECONSTRUCTION_FACTOR)
        r.effective_burden = SELF_BURDEN + r.income_tax_shortfall
        if r.income_tax_shortfall > 0:
            r.warnings.append(
                "住宅ローン控除で所得税がほぼ0円になるため、寄付による所得税の軽減分が還付されず、"
                f"上限額まで寄付すると実質の自己負担は約{r.effective_burden:,}円になります。"
            )

    if income > 20_000_000:
        r.warnings.append("給与収入が高額のため、この計算は正確でない可能性があります。")
    return r
