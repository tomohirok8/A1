import pytest

from furusato.deductions import (
    basic_deduction_it,
    earthquake_deduction,
    life_insurance_deduction,
    medical_deduction,
    self_medication_deduction,
    spouse_deduction,
)
from furusato.limit import calculate
from furusato.models import MEDICAL_DEDUCTION, SELF_MEDICATION, Inputs
from furusato.params import PARAMS_BY_YEAR
from furusato.salary import salary_income

P25 = PARAMS_BY_YEAR[2025]
P26 = PARAMS_BY_YEAR[2026]


@pytest.mark.parametrize(
    "salary, expected",
    [
        (500_000, 0),
        (700_000, 0),  # 69.1万〜74.1万円未満は給与所得なし（令和8・9年分の特例）
        (1_000_000, 260_000),
        (2_195_000, 1_453_000),
        (2_200_000, 1_460_000),
        (5_000_000, 3_560_000),
        (10_000_000, 8_050_000),
    ],
)
def test_salary_income_2026(salary, expected):
    assert salary_income(salary, P26) == expected


def test_salary_income_2025():
    assert salary_income(1_000_000, P25) == 350_000
    assert salary_income(5_000_000, P25) == 3_560_000


def test_basic_deduction_it_2026():
    assert basic_deduction_it(4_890_000, P26) == 1_040_000
    assert basic_deduction_it(4_890_001, P26) == 670_000
    assert basic_deduction_it(6_550_001, P26) == 620_000
    assert basic_deduction_it(23_500_001, P26) == 480_000
    assert basic_deduction_it(11_050_000, P26) == 620_000


def test_single_5m_2026():
    r = calculate(Inputs(year=2026, salary=5_000_000))
    assert r.salary_income == 3_560_000
    assert r.social_insurance == 750_000
    assert r.taxable_it == 1_770_000
    assert r.marginal_rate_pct == 5
    assert r.taxable_res == 2_380_000
    assert r.adjustment == 2_500
    assert r.resident_levy == 235_500
    assert 57_400 <= r.donation_limit <= 57_550


def test_single_5m_2025():
    r = calculate(Inputs(year=2025, salary=5_000_000))
    assert r.taxable_it == 2_130_000
    assert r.marginal_rate_pct == 10
    assert 61_000 <= r.donation_limit <= 61_100


def test_13m_spouse_no_income_child_6():
    """年収1300万円・収入なしの配偶者・6歳の子（16歳未満は扶養控除なし、所得金額調整控除15万円あり）。"""
    r = calculate(Inputs(year=2026, salary=13_000_000, spouse_salary=0, dependents_young=1))
    assert r.salary_income == 11_050_000
    assert r.income_adjustment == 150_000
    assert r.total_income == 10_900_000
    assert r.social_insurance == 1_950_000
    assert r.basic_it == 620_000
    assert r.spouse_it == 0 and r.spouse_res == 0  # 合計所得1,000万円超は配偶者控除の対象外
    assert r.dependents_it == 0 and r.dependents_res == 0
    assert r.taxable_it == 8_330_000
    assert r.marginal_rate_pct == 23
    assert r.taxable_res == 8_520_000
    assert r.adjustment == 2_500
    assert r.resident_levy == 849_500
    assert 257_400 <= r.donation_limit <= 257_500


def test_family_lowers_limit():
    single = calculate(Inputs(year=2026, salary=5_000_000)).donation_limit
    spouse = calculate(Inputs(year=2026, salary=5_000_000, spouse_salary=0)).donation_limit
    kids = calculate(
        Inputs(year=2026, salary=5_000_000, spouse_salary=0, dependents_teen=1, dependents_specific=1)
    ).donation_limit
    assert single > spouse > kids


def test_spouse_deduction_2026():
    assert spouse_deduction("it", 3_560_000, 1_230_000, False, P26) == 380_000
    assert spouse_deduction("res", 3_560_000, 1_230_000, False, P26) == 330_000
    # 配偶者の給与所得が62万円ちょうど（収入136万円）までは配偶者控除、超えると配偶者特別控除
    assert spouse_deduction("it", 3_560_000, 1_360_000, False, P26) == 380_000
    assert spouse_deduction("it", 3_560_000, 1_361_000, False, P26) == 380_000
    assert spouse_deduction("it", 3_560_000, 2_070_000, False, P26) == 30_000  # 所得133万円
    assert spouse_deduction("it", 3_560_000, 2_100_000, False, P26) == 0
    assert spouse_deduction("it", 10_500_000, 0, False, P26) == 0
    assert spouse_deduction("it", 3_560_000, None, False, P26) == 0


def test_spouse_deduction_2025():
    assert spouse_deduction("it", 3_560_000, 1_230_000, False, P25) == 380_000


def test_medical_deduction():
    assert medical_deduction(300_000, 0, 3_560_000, P26) == 200_000
    assert medical_deduction(300_000, 100_000, 3_560_000, P26) == 100_000
    assert medical_deduction(300_000, 0, 1_000_000, P26) == 250_000
    assert medical_deduction(50_000, 0, 3_560_000, P26) == 0
    assert medical_deduction(5_000_000, 0, 3_560_000, P26) == 2_000_000


def test_self_medication_deduction():
    assert self_medication_deduction(50_000, 0, P26) == 38_000
    assert self_medication_deduction(10_000, 0, P26) == 0
    assert self_medication_deduction(500_000, 0, P26) == 88_000


def test_medical_mode_lowers_limit():
    base = calculate(Inputs(year=2026, salary=5_000_000)).donation_limit
    med = calculate(
        Inputs(year=2026, salary=5_000_000, medical_mode=MEDICAL_DEDUCTION, medical_paid=300_000)
    )
    assert med.medical == 200_000
    assert med.donation_limit < base


def test_self_medication_requires_checkup():
    no = calculate(Inputs(year=2026, salary=5_000_000, medical_mode=SELF_MEDICATION, medical_paid=50_000))
    assert no.medical == 0 and no.warnings
    yes = calculate(
        Inputs(
            year=2026, salary=5_000_000, medical_mode=SELF_MEDICATION,
            medical_paid=50_000, health_checkup_done=True,
        )
    )
    assert yes.medical == 38_000 and not yes.warnings


def life(kind, p=P26, young=False, **kw):
    args = dict(general_new=0, general_old=0, care=0, annuity_new=0, annuity_old=0)
    args.update(kw)
    return life_insurance_deduction(
        kind, args["general_new"], args["general_old"], args["care"],
        args["annuity_new"], args["annuity_old"], young, p,
    )


def test_life_insurance_income_tax():
    assert life("it", general_new=15_000) == 15_000
    assert life("it", general_new=30_000) == 25_000
    assert life("it", general_new=60_000) == 35_000
    assert life("it", general_new=100_000) == 40_000
    assert life("it", care=100_000) == 40_000
    assert life("it", annuity_new=100_000) == 40_000
    # 旧契約のみ
    assert life("it", general_old=80_000) == 45_000
    assert life("it", general_old=200_000) == 50_000
    # 新旧併用: 旧契約のみ（上限5万円）と、新旧合算（上限4万円）の大きい方
    assert life("it", general_old=80_000, general_new=30_000) == 45_000
    assert life("it", general_old=40_000, general_new=30_000) == 40_000
    # 3区分合計の上限12万円
    assert life("it", general_old=200_000, care=100_000, annuity_new=100_000) == 120_000


def test_life_insurance_young_dependent_special():
    assert life("it", young=True, general_new=30_000) == 30_000
    assert life("it", young=True, general_new=100_000) == 55_000
    assert life("it", young=True, general_new=200_000) == 60_000
    assert life("it", young=True, care=100_000) == 40_000  # 介護医療は対象外
    assert life("res", young=True, general_new=100_000) == 28_000  # 住民税は変わらない
    assert life("it", p=P25, young=True, general_new=100_000) == 40_000  # 令和7年分は特例なし
    assert life("it", young=True, general_new=200_000, care=100_000, annuity_new=100_000) == 120_000


def test_life_insurance_resident_tax():
    assert life("res", general_new=12_000) == 12_000
    assert life("res", general_new=30_000) == 21_000
    assert life("res", general_new=100_000) == 28_000
    assert life("res", general_old=80_000) == 35_000
    assert life("res", general_old=200_000, care=100_000, annuity_new=100_000) == 70_000


def test_earthquake_deduction():
    assert earthquake_deduction("it", 20_000, 0, P26) == 20_000
    assert earthquake_deduction("it", 60_000, 0, P26) == 50_000
    assert earthquake_deduction("res", 20_000, 0, P26) == 10_000
    assert earthquake_deduction("res", 60_000, 0, P26) == 25_000
    assert earthquake_deduction("it", 0, 15_000, P26) == 12_500
    assert earthquake_deduction("res", 0, 15_000, P26) == 10_000
    assert earthquake_deduction("it", 45_000, 20_000, P26) == 50_000
    assert earthquake_deduction("res", 20_000, 20_000, P26) == 20_000


def test_insurance_deductions_lower_limit():
    base = calculate(Inputs(year=2026, salary=5_000_000))
    ins = calculate(
        Inputs(year=2026, salary=5_000_000, life_general_new=80_000, quake_premium=30_000)
    )
    assert ins.life_it == 40_000 and ins.life_res == 28_000
    assert ins.quake_it == 30_000 and ins.quake_res == 15_000
    assert ins.donation_limit < base.donation_limit


def test_young_dependent_raises_life_deduction_in_calculation():
    with_child = calculate(
        Inputs(year=2026, salary=5_000_000, dependents_young=1, life_general_new=100_000)
    )
    without = calculate(Inputs(year=2026, salary=5_000_000, life_general_new=100_000))
    assert with_child.life_it == 55_000 and without.life_it == 40_000


def test_housing_loan_does_not_change_limit_but_can_waste_income_tax_refund():
    base = calculate(Inputs(year=2026, salary=5_000_000))
    r = calculate(Inputs(year=2026, salary=5_000_000, loan_balance=30_000_000, loan_limit=45_000_000))
    assert r.loan_credit == 210_000
    assert r.income_tax_base == 88_500
    assert r.loan_credit_it == 88_500
    assert r.income_tax == 0
    assert r.loan_credit_res == 97_500
    assert r.resident_levy == base.resident_levy == 235_500
    assert r.resident_levy_after_credit == 138_000
    assert r.donation_limit == base.donation_limit
    assert r.income_tax_shortfall > 0
    assert r.effective_burden > 2_000
    assert r.warnings


def test_housing_loan_small_credit_has_no_shortfall():
    r = calculate(Inputs(year=2026, salary=5_000_000, loan_balance=1_000_000, loan_limit=1_000_000))
    assert r.loan_credit == 7_000
    assert r.income_tax_shortfall == 0 and not r.warnings


def test_housing_loan_resident_cap():
    r = calculate(Inputs(year=2026, salary=5_000_000, loan_balance=60_000_000, loan_limit=60_000_000))
    assert r.loan_credit_res == 97_500


def test_zero_tax_gives_zero_limit():
    assert calculate(Inputs(year=2026, salary=1_000_000)).donation_limit == 0


def test_spouse_young_dependent_counts_for_life_special():
    base = dict(year=2026, salary=5_000_000, spouse_salary=0, life_general_new=100_000)
    assert calculate(Inputs(**base)).life_it == 40_000
    assert calculate(Inputs(**base, spouse_young_dependent=True)).life_it == 55_000
    # 配偶者がいない場合は無視する
    no_spouse = dict(year=2026, salary=5_000_000, life_general_new=100_000, spouse_young_dependent=True)
    assert calculate(Inputs(**no_spouse)).life_it == 40_000


def test_resident_tax_total_includes_per_capita_levy():
    r = calculate(Inputs(year=2026, salary=5_000_000))
    assert r.resident_per_capita == 5_000
    assert r.resident_tax == r.resident_levy_after_credit + 5_000 == 240_500


def test_resident_tax_total_uses_levy_after_housing_loan_credit():
    r = calculate(Inputs(year=2026, salary=5_000_000, loan_balance=30_000_000, loan_limit=45_000_000))
    assert r.resident_tax == 138_000 + 5_000


def test_income_adjustment_deduction_for_young_dependent():
    r = calculate(Inputs(year=2026, salary=9_000_000, dependents_young=1))
    assert r.income_adjustment == 50_000
    assert r.total_income == r.salary_income - 50_000


def test_income_adjustment_deduction_caps_at_150k_and_needs_eligibility():
    assert calculate(Inputs(year=2026, salary=13_000_000, special_disabled_household=True)).income_adjustment == 150_000
    assert calculate(Inputs(year=2026, salary=13_000_000, dependents_general=1)).income_adjustment == 0
    assert calculate(Inputs(year=2026, salary=8_500_000, dependents_young=1)).income_adjustment == 0


def test_income_adjustment_lowers_donation_limit():
    base = calculate(Inputs(year=2026, salary=9_000_000))
    adj = calculate(Inputs(year=2026, salary=9_000_000, dependents_young=1))
    assert adj.donation_limit < base.donation_limit


def test_income_tax_breakdown_fields():
    r = calculate(Inputs(year=2026, salary=13_000_000, spouse_salary=0, dependents_young=1))
    after_credit = r.income_tax_base - r.loan_credit_it
    assert r.reconstruction_tax == after_credit * 21 // 1000
    assert r.income_tax == after_credit + r.reconstruction_tax


def test_resident_rate_inputs_change_levy_and_limit():
    std = calculate(Inputs(year=2026, salary=5_000_000))
    assert std.resident_rate_pct == 10
    other = calculate(Inputs(year=2026, salary=5_000_000, pref_rate_pct=4.025, city_rate_pct=6))
    assert other.resident_rate_pct == 10.025
    assert other.resident_levy_gross > std.resident_levy_gross


def test_resident_deduction_overrides():
    auto = calculate(Inputs(year=2026, salary=5_000_000, life_general_new=100_000, quake_premium=50_000))
    manual = calculate(
        Inputs(year=2026, salary=5_000_000, res_social_insurance=500_000,
               res_life_deduction=28_000, res_quake_deduction=25_000)
    )
    assert manual.resident_social_insurance == 500_000
    assert manual.life_res == 28_000 and manual.quake_res == 25_000
    assert auto.life_res == 28_000 and auto.quake_res == 25_000
    assert manual.taxable_res != auto.taxable_res  # 社会保険料控除の違い


def test_resident_deduction_override_is_capped_with_warning():
    r = calculate(Inputs(year=2026, salary=5_000_000, res_life_deduction=200_000, res_quake_deduction=90_000))
    assert r.life_res == 70_000 and r.quake_res == 25_000
    assert len(r.warnings) == 2


def test_donation_at_limit_leaves_about_2000_yen_burden():
    kw = dict(year=2026, salary=5_000_000)
    limit = calculate(Inputs(**kw)).donation_limit
    r = calculate(Inputs(donated=limit, **kw))
    assert r.remaining_limit == 0 and r.over_limit == 0
    assert 1_800 <= r.actual_burden <= 2_200
    assert r.income_tax_after < r.income_tax and r.resident_tax_after < r.resident_tax


def test_donation_partial_shows_remaining_and_zero_without_donation():
    kw = dict(year=2026, salary=5_000_000)
    base = calculate(Inputs(**kw))
    assert base.donated == 0 and base.income_tax_after == base.income_tax
    assert base.resident_tax_after == base.resident_tax and base.actual_burden == 0
    r = calculate(Inputs(donated=30_000, **kw))
    assert r.remaining_limit == base.donation_limit - 30_000
    assert r.donation_deduction_it == 28_000 and r.donation_basic_res == 2_800


def test_donation_over_limit_warns_and_burden_grows():
    kw = dict(year=2026, salary=5_000_000)
    limit = calculate(Inputs(**kw)).donation_limit
    r = calculate(Inputs(donated=limit + 50_000, **kw))
    assert r.over_limit == 50_000 and r.remaining_limit == 0
    assert r.actual_burden > 40_000
    assert any("上限額" in w for w in r.warnings)


def test_unsupported_year_uses_nearest_params_with_warning():
    r = calculate(Inputs(year=2027, salary=5_000_000))
    assert r.donation_limit == calculate(Inputs(year=2026, salary=5_000_000)).donation_limit
    assert any("2027年分の税制には未対応" in w for w in r.warnings)
