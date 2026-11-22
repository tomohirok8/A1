from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

MEDICAL_NONE = "none"
MEDICAL_DEDUCTION = "medical"
SELF_MEDICATION = "self_medication"
MEDICAL_MODES = (MEDICAL_NONE, MEDICAL_DEDUCTION, SELF_MEDICATION)


@dataclass(frozen=True)
class Inputs:
    year: int
    salary: int
    social_insurance: Optional[int] = None  # None なら推定
    spouse_salary: Optional[int] = None  # None なら配偶者なし
    spouse_senior: bool = False
    spouse_young_dependent: bool = False  # 配偶者に23歳未満の扶養親族がいる
    dependents_young: int = 0  # 0〜15歳（扶養控除なし）
    dependents_teen: int = 0  # 16〜18歳
    dependents_specific: int = 0  # 19〜22歳
    dependents_general: int = 0  # 23〜69歳
    dependents_senior: int = 0  # 70歳以上
    special_disabled_household: bool = False  # 本人・同一生計配偶者・扶養親族に特別障害者がいる（所得金額調整控除）
    medical_mode: str = MEDICAL_NONE
    medical_paid: int = 0  # 医療費の支払額、またはスイッチOTC医薬品の購入額
    medical_reimbursed: int = 0  # 保険金などで補填される額
    health_checkup_done: bool = False  # セルフメディケーションの適用要件
    life_general_new: int = 0  # 一般生命保険料（2012年以後の契約）
    life_general_old: int = 0  # 一般生命保険料（2011年以前の契約）
    life_care: int = 0  # 介護医療保険料
    life_annuity_new: int = 0  # 個人年金保険料（2012年以後の契約）
    life_annuity_old: int = 0  # 個人年金保険料（2011年以前の契約）
    quake_premium: int = 0  # 地震保険料
    quake_old_long: int = 0  # 旧長期損害保険料
    loan_balance: int = 0
    loan_limit: int = 0
    loan_rate_pct: float = 0.7
    pref_rate_pct: float = 4.0  # 都道府県民税の所得割の税率
    city_rate_pct: float = 6.0  # 区市町村民税の所得割の税率
    # 住民税の控除額を直接入力する場合（None なら所得税側の入力から自動計算）
    res_social_insurance: Optional[int] = None
    res_life_deduction: Optional[int] = None
    res_quake_deduction: Optional[int] = None
    donated: int = 0  # 実際にふるさと納税した（する）額


@dataclass
class Result:
    salary_deduction: int = 0
    salary_income: int = 0
    income_adjustment: int = 0  # 所得金額調整控除
    total_income: int = 0  # 合計所得金額（給与所得 − 所得金額調整控除）
    social_insurance: int = 0
    basic_it: int = 0
    basic_res: int = 0
    spouse_it: int = 0
    spouse_res: int = 0
    dependents_it: int = 0
    dependents_res: int = 0
    medical: int = 0
    life_it: int = 0
    life_res: int = 0
    quake_it: int = 0
    quake_res: int = 0
    taxable_it: int = 0
    taxable_res: int = 0
    marginal_rate_pct: int = 0
    income_tax_base: int = 0
    loan_credit: int = 0
    loan_credit_it: int = 0
    loan_credit_res: int = 0
    reconstruction_tax: int = 0  # 復興特別所得税
    income_tax: int = 0  # 差引所得税額（住宅ローン控除後・復興特別所得税を含む）
    resident_rate_pct: float = 10.0  # 所得割の税率（都道府県 + 区市町村）
    resident_social_insurance: int = 0  # 住民税の社会保険料控除
    resident_levy_gross: int = 0
    adjustment: int = 0
    resident_levy: int = 0  # 調整控除後・税額控除前（上限額の基準）
    resident_levy_after_credit: int = 0  # 住宅ローン控除後
    resident_per_capita: int = 0  # 均等割（森林環境税を含む）
    resident_tax: int = 0  # 住民税の年額（所得割・住宅ローン控除後 + 均等割）。寄付前
    donation_limit: int = 0
    # --- 実際の寄付額を反映した結果（donated が 0 なら寄付前と同じ） ---
    donated: int = 0
    remaining_limit: int = 0  # 上限額までの残り
    over_limit: int = 0  # 上限額を超えた寄付額
    donation_deduction_it: int = 0  # 寄附金控除（所得税）
    taxable_it_after: int = 0
    marginal_rate_pct_after: int = 0
    income_tax_after: int = 0  # 差引所得税額（復興特別所得税を含む）
    donation_basic_res: int = 0  # 住民税の寄附金税額控除（基本分）
    donation_special_res: int = 0  # 住民税の寄附金税額控除（特例分）
    resident_levy_after_donation: int = 0  # 所得割額（寄付後・住宅ローン控除後）
    loan_credit_res_after: int = 0
    resident_tax_after: int = 0  # 住民税の年額（寄付後）
    income_tax_reduction: int = 0
    resident_tax_reduction: int = 0
    actual_burden: int = 0  # 寄付額 − 所得税・住民税の軽減額
    income_tax_shortfall: int = 0  # 住宅ローン控除で所得税が尽き、還付を受けられない分
    effective_burden: int = 2000
    warnings: List[str] = field(default_factory=list)
