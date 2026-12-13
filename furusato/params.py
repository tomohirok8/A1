"""年度ごとの税率・控除額。税制改正はここを直す。

2025年（令和7年分）：令和7年度税制改正後の制度。
2026年（令和8年分）：令和8年度税制改正後の制度。
  出典：国税庁「令和8年4月 源泉所得税の改正のあらまし」、同「令和8年度税制改正
  （基礎控除の引上げ等関係）Q&A」、財務省「令和8年度税制改正の大綱」（個人住民税）。
"""
from __future__ import annotations

from dataclasses import dataclass
from math import inf
from typing import Dict, Tuple


@dataclass(frozen=True)
class Schedule:
    """保険料控除の段階式。(払込額の上限, 割る数, 加算額) を順に当てはめ、超えたら cap。"""

    tiers: Tuple[Tuple[int, int, int], ...]
    cap: int


@dataclass(frozen=True)
class TaxParams:
    # 給与所得控除: (収入の上限, 率%, 加算額)。控除額 = 収入 × 率% + 加算額
    salary_brackets: Tuple[Tuple[float, int, int], ...]
    # 給与所得控除の最低保障額の特例（令和8・9年分）で、収入69.1万〜220万円未満の給与所得を個別に定める
    salary_low_special: bool
    salary_min_base: int  # 特例前の最低保障額（収入がこれ以下なら給与所得0）
    # 基礎控除: (合計所得の上限, 控除額)
    basic_it: Tuple[Tuple[float, int], ...]
    basic_res: Tuple[Tuple[float, int], ...]
    # 配偶者控除の対象となる配偶者の合計所得上限
    spouse_income_limit: int
    # 配偶者控除: (一般, 老人)。各要素は納税者の合計所得 (900万以下, 950万以下, 1000万以下)
    spouse_deduction: Dict[str, Tuple[Tuple[int, ...], Tuple[int, ...]]]
    # 配偶者特別控除: (配偶者の合計所得の上限, (900万以下, 950万以下, 1000万以下))
    spouse_special: Dict[str, Tuple[Tuple[int, Tuple[int, ...]], ...]]
    # 扶養控除: (一般, 特定, 老人)
    dependent: Dict[str, Tuple[int, int, int]]
    # 所得税の速算表: (課税所得の上限, 税率%, 控除額)
    income_tax_brackets: Tuple[Tuple[float, int, int], ...]
    reconstruction_permille: int
    # 調整控除: 人的控除差のうち基礎控除分
    adjustment_basic_diff: int
    # 住宅ローン控除の住民税への繰越: 課税総所得 × 率% と上限額のいずれか小さい額
    loan_resident_pct: int
    loan_resident_cap: int
    # 医療費控除・セルフメディケーション税制
    medical_cap: int
    medical_floor: int
    medical_income_pct: int
    self_med_floor: int
    self_med_cap: int
    # 社会保険料の推定率%
    social_insurance_pct: int
    # 生命保険料控除
    life_it_new: Schedule
    life_it_new_young: Schedule  # 23歳未満の扶養親族がいる場合の一般生命保険料（新契約）
    life_it_old: Schedule
    life_res_new: Schedule
    life_res_old: Schedule
    life_young_special: bool
    life_total_cap_it: int
    life_total_cap_res: int
    # 地震保険料控除
    quake_it_cap: int
    quake_res_cap: int
    quake_old_it: Schedule
    quake_old_res: Schedule


_MAN = 10_000

_MAN = 10_000

_QUAKE_OLD_IT = Schedule(((10_000, 1, 0), (20_000, 2, 5_000)), 15_000)
_QUAKE_OLD_RES = Schedule(((5_000, 1, 0), (15_000, 2, 2_500)), 10_000)

_LIFE = dict(
    life_it_new=Schedule(((20_000, 1, 0), (40_000, 2, 10_000), (80_000, 4, 20_000)), 40_000),
    life_it_new_young=Schedule(((30_000, 1, 0), (60_000, 2, 15_000), (120_000, 4, 30_000)), 60_000),
    life_it_old=Schedule(((25_000, 1, 0), (50_000, 2, 12_500), (100_000, 4, 25_000)), 50_000),
    life_res_new=Schedule(((12_000, 1, 0), (32_000, 2, 6_000), (56_000, 4, 14_000)), 28_000),
    life_res_old=Schedule(((15_000, 1, 0), (40_000, 2, 7_500), (70_000, 4, 17_500)), 35_000),
    life_total_cap_it=120_000,
    life_total_cap_res=70_000,
    quake_it_cap=50_000,
    quake_res_cap=25_000,
    quake_old_it=_QUAKE_OLD_IT,
    quake_old_res=_QUAKE_OLD_RES,
)

_COMMON = dict(
    salary_min_base=0,
    basic_res=(
        (2400 * _MAN, 430_000),
        (2450 * _MAN, 290_000),
        (2500 * _MAN, 150_000),
        (inf, 0),
    ),
    spouse_deduction={
        "it": ((380_000, 260_000, 130_000), (480_000, 320_000, 160_000)),
        "res": ((330_000, 220_000, 110_000), (380_000, 260_000, 130_000)),
    },
    spouse_special={
        "it": (
            (950_000, (380_000, 260_000, 130_000)),
            (1_000_000, (360_000, 240_000, 120_000)),
            (1_050_000, (310_000, 210_000, 110_000)),
            (1_100_000, (260_000, 180_000, 90_000)),
            (1_150_000, (210_000, 140_000, 70_000)),
            (1_200_000, (160_000, 110_000, 60_000)),
            (1_250_000, (110_000, 80_000, 40_000)),
            (1_300_000, (60_000, 40_000, 20_000)),
            (1_330_000, (30_000, 20_000, 10_000)),
        ),
        "res": (
            (1_000_000, (330_000, 220_000, 110_000)),
            (1_050_000, (310_000, 210_000, 110_000)),
            (1_100_000, (260_000, 180_000, 90_000)),
            (1_150_000, (210_000, 140_000, 70_000)),
            (1_200_000, (160_000, 110_000, 60_000)),
            (1_250_000, (110_000, 80_000, 40_000)),
            (1_300_000, (60_000, 40_000, 20_000)),
            (1_330_000, (30_000, 20_000, 10_000)),
        ),
    },
    dependent={
        "it": (380_000, 630_000, 480_000),
        "res": (330_000, 450_000, 380_000),
    },
    income_tax_brackets=(
        (1_950_000, 5, 0),
        (3_300_000, 10, 97_500),
        (6_950_000, 20, 427_500),
        (9_000_000, 23, 636_000),
        (18_000_000, 33, 1_536_000),
        (40_000_000, 40, 2_796_000),
        (inf, 45, 4_796_000),
    ),
    reconstruction_permille=21,
    adjustment_basic_diff=50_000,
    loan_resident_pct=5,
    loan_resident_cap=97_500,
    medical_cap=2_000_000,
    medical_floor=100_000,
    medical_income_pct=5,
    self_med_floor=12_000,
    self_med_cap=88_000,
    social_insurance_pct=15,
    life_young_special=True,
    **_LIFE,
)

# 令和7年分
PARAMS_R7 = TaxParams(
    salary_brackets=(
        (1_900_000, 0, 650_000),
        (3_600_000, 30, 80_000),
        (6_600_000, 20, 440_000),
        (8_500_000, 10, 1_100_000),
        (inf, 0, 1_950_000),
    ),
    salary_low_special=False,
    basic_it=(
        (132 * _MAN, 950_000),
        (336 * _MAN, 880_000),
        (489 * _MAN, 680_000),
        (655 * _MAN, 630_000),
        (2350 * _MAN, 580_000),
        (2400 * _MAN, 480_000),
        (2450 * _MAN, 320_000),
        (2500 * _MAN, 160_000),
        (inf, 0),
    ),
    spouse_income_limit=580_000,
    **{**_COMMON, "salary_min_base": 650_000, "life_young_special": False},
)

# 令和8年分（令和9年度の個人住民税）。令和8・9年分の特例を含む。
PARAMS_R8 = TaxParams(
    salary_brackets=(
        (1_900_000, 0, 740_000),
        (3_600_000, 30, 80_000),
        (6_600_000, 20, 440_000),
        (8_500_000, 10, 1_100_000),
        (inf, 0, 1_950_000),
    ),
    salary_low_special=True,
    basic_it=(
        (489 * _MAN, 1_040_000),
        (655 * _MAN, 670_000),
        (2350 * _MAN, 620_000),
        (2400 * _MAN, 480_000),
        (2450 * _MAN, 320_000),
        (2500 * _MAN, 160_000),
        (inf, 0),
    ),
    spouse_income_limit=620_000,
    **{**_COMMON, "salary_min_base": 690_000},
)

PARAMS_BY_YEAR: Dict[int, TaxParams] = {
    2025: PARAMS_R7,
    2026: PARAMS_R8,
}

# 年の追加で選べる範囲
MIN_YEAR = 2020
MAX_YEAR = 2100


def params_year(year: int) -> int:
    """計算に使う税制の年。未対応の年は、いちばん近い対応済みの年で代用する。"""
    return min(PARAMS_BY_YEAR, key=lambda y: abs(y - year))
