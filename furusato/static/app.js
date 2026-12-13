"use strict";

// 画面の入力を集めて Python 側の /api/calculate に送り、結果を表示する。計算と保存は Python 側で行う。

const form = document.getElementById("form");
const els = form.elements;

const PAID_LABELS = {
  medical: "支払った医療費",
  self_medication: "対象医薬品（スイッチOTC）の購入額",
};

function yen(value) {
  return `${Number(value).toLocaleString("ja-JP")}円`;
}

function num(name) {
  const raw = els[name].value.trim();
  return raw === "" ? 0 : Number(raw);
}

function collect() {
  const hasSpouse = els.has_spouse.checked;
  const hasLoan = els.has_loan.checked;
  const resManual = els.res_manual.checked;
  const mode = els.medical_mode.value;
  const medical = mode !== "none";
  return {
    year: Number(els.year.value),
    salary: num("salary"),
    social_insurance: els.social_manual.checked ? num("social_insurance") : null,
    spouse_salary: hasSpouse ? num("spouse_salary") : null,
    spouse_senior: hasSpouse && els.spouse_senior.checked,
    spouse_young_dependent: hasSpouse && els.spouse_young_dependent.checked,
    dependents_young: num("dependents_young"),
    dependents_teen: num("dependents_teen"),
    dependents_specific: num("dependents_specific"),
    dependents_general: num("dependents_general"),
    dependents_senior: num("dependents_senior"),
    special_disabled_household: els.special_disabled_household.checked,
    medical_mode: mode,
    medical_paid: medical ? num("medical_paid") : 0,
    medical_reimbursed: medical ? num("medical_reimbursed") : 0,
    health_checkup_done: mode === "self_medication" && els.health_checkup_done.checked,
    life_general_new: num("life_general_new"),
    life_general_old: num("life_general_old"),
    life_care: num("life_care"),
    life_annuity_new: num("life_annuity_new"),
    life_annuity_old: num("life_annuity_old"),
    quake_premium: num("quake_premium"),
    quake_old_long: num("quake_old_long"),
    loan_balance: hasLoan ? num("loan_balance") : 0,
    loan_limit: hasLoan ? num("loan_limit") : 0,
    loan_rate_pct: hasLoan ? num("loan_rate_pct") : 0.7,
    donated: num("donated"),
    pref_rate_pct: els.pref_rate_pct.value.trim() === "" ? 0 : Number(els.pref_rate_pct.value),
    city_rate_pct: els.city_rate_pct.value.trim() === "" ? 0 : Number(els.city_rate_pct.value),
    res_social_insurance: resManual ? num("res_social_insurance") : null,
    res_life_deduction: resManual ? num("res_life_deduction") : null,
    res_quake_deduction: resManual ? num("res_quake_deduction") : null,
  };
}

function updateVisibility() {
  for (const el of document.querySelectorAll("[data-show-if]")) {
    el.hidden = !els[el.dataset.showIf].checked;
  }
  const mode = els.medical_mode.value;
  for (const el of document.querySelectorAll("[data-medical]")) {
    el.hidden = !el.dataset.medical.split(" ").includes(mode);
  }
  if (PAID_LABELS[mode]) {
    document.getElementById("medical_paid_label").textContent = PAID_LABELS[mode];
  }
}

function heading(label) {
  const tr = document.createElement("tr");
  const th = document.createElement("th");
  th.colSpan = 3;
  th.scope = "colgroup";
  th.textContent = label;
  tr.appendChild(th);
  return tr;
}

function text(label, value, note) {
  return row(label, value, note, true);
}

function row(label, value, note, raw) {
  const tr = document.createElement("tr");
  for (const [text, cls] of [[label, ""], [raw ? value : yen(value), "num"], [note || "", "note"]]) {
    const td = document.createElement("td");
    td.textContent = text;
    if (cls) td.className = cls;
    tr.appendChild(td);
  }
  return tr;
}

function signedYen(value) {
  if (value === 0) return "0円";
  return `${value > 0 ? "+" : "−"}${Math.abs(value).toLocaleString("ja-JP")}円`;
}

function compareRow(label, before, after, fmt = yen, diff = true) {
  const tr = document.createElement("tr");
  const cells = [
    [label, ""],
    [fmt(before), "num"],
    [fmt(after), "num"],
    [diff ? signedYen(after - before) : "", "num"],
  ];
  for (const [t, cls] of cells) {
    const td = document.createElement("td");
    td.textContent = t;
    if (cls) td.className = cls;
    tr.appendChild(td);
  }
  return tr;
}

function renderCompare(r) {
  const pct = (v) => `${v}%`;
  document.getElementById("compare").replaceChildren(
    compareRow("所得税の課税所得", r.taxable_it, r.taxable_it_after),
    compareRow("所得税率", r.marginal_rate_pct, r.marginal_rate_pct_after, pct, false),
    compareRow("差引所得税額", r.income_tax, r.income_tax_after),
    compareRow("住民税 所得割額", r.resident_levy_after_credit, r.resident_levy_after_donation),
    compareRow("住民税の年額（均等割込み）", r.resident_tax, r.resident_tax_after),
    compareRow("所得税＋住民税", r.income_tax + r.resident_tax, r.income_tax_after + r.resident_tax_after),
  );
}

function render(r) {
  document.getElementById("error").hidden = true;
  document.getElementById("limit").textContent = yen(Math.floor(r.donation_limit / 1000) * 1000);
  document.getElementById("limit-note").textContent =
    `千円未満を切り捨てています（計算値：${yen(r.donation_limit)}）。自己負担は2,000円です。`;

  const floor1000 = (n) => Math.floor(n / 1000) * 1000;
  document.getElementById("donated-out").textContent = yen(r.donated);
  document.getElementById("remaining-out").textContent = yen(floor1000(r.remaining_limit));
  renderCompare(r);

  const warnings = document.getElementById("warnings");
  warnings.replaceChildren(
    ...r.warnings.map((w) => {
      const li = document.createElement("li");
      li.textContent = w;
      return li;
    }),
  );

  const manualSocial = els.social_manual.checked;
  document.getElementById("breakdown").replaceChildren(
    heading("所得"),
    row("給与所得控除", r.salary_deduction),
    row("給与所得", r.salary_income),
    row("所得金額調整控除", r.income_adjustment, "給与収入850万円超で23歳未満の扶養親族または特別障害者がいる場合"),
    row("合計所得金額", r.total_income),
    heading("所得税"),
    row("社会保険料控除", r.social_insurance, manualSocial ? "" : "推定"),
    row("基礎控除", r.basic_it),
    row("配偶者控除", r.spouse_it),
    row("扶養控除", r.dependents_it),
    row("医療費控除等", r.medical),
    row("生命保険料控除", r.life_it),
    row("地震保険料控除", r.quake_it),
    row("課税所得", r.taxable_it),
    text("所得税率", `${r.marginal_rate_pct}%`),
    row("所得税額（税額控除前）", r.income_tax_base),
    row("住宅ローン控除", r.loan_credit_it),
    row("復興特別所得税", r.reconstruction_tax, "住宅ローン控除後の税額 × 2.1%"),
    row("差引所得税額", r.income_tax, "住宅ローン控除後の所得税 + 復興特別所得税"),
    heading("住民税"),
    row("社会保険料控除", r.resident_social_insurance, els.res_manual.checked ? "入力値" : manualSocial ? "" : "推定"),
    row("基礎控除", r.basic_res),
    row("配偶者控除", r.spouse_res),
    row("扶養控除", r.dependents_res),
    row("医療費控除等", r.medical),
    row("生命保険料控除", r.life_res),
    row("地震保険料控除", r.quake_res),
    row("課税所得", r.taxable_res),
    text("所得割の税率", `${r.resident_rate_pct}%`),
    row("所得割額（調整控除前）", r.resident_levy_gross),
    row("調整控除", r.adjustment),
    row("所得割額（調整控除後）", r.resident_levy, "上限額の2割の基準"),
    row("住宅ローン控除（住民税分）", r.loan_credit_res),
    row("所得割額（住宅ローン控除後）", r.resident_levy_after_credit),
    row("均等割", r.resident_per_capita, "市町村3,000＋都道府県1,000＋森林環境税1,000"),
    row("住民税の年額（寄付前）", r.resident_tax, "非課税の判定は含みません"),
    heading("ふるさと納税の反映（寄付額を入力した場合）"),
    row("寄付額", r.donated),
    row("寄附金控除（所得税）", r.donation_deduction_it, "寄付額 − 2,000円（所得の40%まで）"),
    row("寄附金税額控除 基本分（住民税）", r.donation_basic_res, "（寄付額 − 2,000円）× 住民税率"),
    row("寄附金税額控除 特例分（住民税）", r.donation_special_res, "所得割の2割まで"),
    row("所得税の軽減額", r.income_tax_reduction, "確定申告で還付"),
    row("住民税の軽減額", r.resident_tax_reduction, "翌年度の住民税から控除"),
    row("実質の自己負担額", r.actual_burden, "寄付額 − 軽減額の合計（目安）"),
  );
}

function showError(message) {
  const el = document.getElementById("error");
  el.textContent = message;
  el.hidden = false;
}

let latest = 0;
let timer = null;

async function recalc() {
  const id = ++latest;
  try {
    const res = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collect()),
    });
    const body = await res.json();
    if (id !== latest) return; // 古い応答は捨てる
    if (res.ok) {
      document.getElementById("save").disabled = false;
      render(body);
    } else {
      document.getElementById("save").disabled = true;
      showError(body.error || "計算できませんでした。");
    }
  } catch (e) {
    if (id === latest) showError("サーバーに接続できません。起動中のウィンドウを確認してください。");
  }
}

let savedData = {}; // 年 → { saved_at, inputs }
let yearRange = { min: 0, max: 0 };
let currentYear = 0;
let baseline = ""; // 最後に表示・保存した時点の入力。未保存の変更の判定に使う

function isDirty() {
  return JSON.stringify({ ...collect(), year: currentYear }) !== baseline;
}

function updateSaveStatus() {
  const saved = savedData[currentYear];
  let text = `${currentYear}年：まだ保存していません。`;
  if (saved) {
    const at = saved.saved_at ? new Date(saved.saved_at).toLocaleString("ja-JP") : "日時不明";
    text = `${currentYear}年：保存済み（${at}）`;
    if (isDirty()) text += "。未保存の変更があります。";
  }
  document.getElementById("save-status").textContent = text;
}

function askConfirm(message, okLabel) {
  const dialog = document.getElementById("confirm");
  document.getElementById("confirm-message").textContent = message;
  document.getElementById("confirm-ok").textContent = okLabel;
  dialog.returnValue = "";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
  });
}

async function confirmDiscard() {
  return !isDirty() || askConfirm(`${currentYear}年に保存していない変更があります。破棄しますか？`, "破棄する");
}

async function postSave(inputs, overwrite) {
  const res = await fetch("/api/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ inputs, overwrite }),
  });
  return { status: res.status, body: await res.json() };
}

async function save() {
  const inputs = collect();
  try {
    let { status, body } = await postSave(inputs, false);
    if (status === 409) {
      if (!(await askConfirm(`${body.error}上書きしますか？`, "上書きする"))) return;
      ({ status, body } = await postSave(inputs, true));
    }
    if (status !== 200) {
      showError(body.error || "保存できませんでした。");
      return;
    }
    savedData[inputs.year] = body;
    baseline = JSON.stringify(inputs);
    document.getElementById("error").hidden = true;
    updateSaveStatus();
  } catch (e) {
    showError("サーバーに接続できません。起動中のウィンドウを確認してください。");
  }
}

function yearLabel(y) {
  const era = y === 2019 ? "令和元" : `令和${y - 2018}`;
  return `${y}年（${era}年分の所得税）`;
}

function addYearOption(year) {
  const options = [...els.year.options];
  if (options.some((o) => Number(o.value) === year)) return;
  const opt = document.createElement("option");
  opt.value = year;
  opt.textContent = yearLabel(year);
  els.year.insertBefore(opt, options.find((o) => Number(o.value) < year) || null);
}

// その年の保存済みデータ（なければ初期値）を画面に出す
function showYear(year) {
  form.reset();
  els.year.value = String(year);
  currentYear = year;
  const years = [...els.year.options].map((o) => Number(o.value));
  document.getElementById("year-error").hidden = true;
  // form.reset() で消えないよう defaultValue に入れる
  document.getElementById("new-year").defaultValue = Math.min(Math.max(...years) + 1, yearRange.max);
  if (savedData[year]) {
    try {
      applyInputs({ ...savedData[year].inputs, year });
    } catch (e) {
      showError(`${year}年の保存データを表示できません。${e.message}`);
    }
  }
  baseline = JSON.stringify(collect());
  schedule();
}

async function switchYear(year) {
  if (year === currentYear) return;
  if (await confirmDiscard()) showYear(year);
  else els.year.value = String(currentYear);
}

async function addYear() {
  const year = Number(document.getElementById("new-year").value);
  const error = document.getElementById("year-error");
  const valid = Number.isInteger(year) && year >= yearRange.min && year <= yearRange.max;
  error.hidden = valid;
  if (!valid) {
    error.textContent = `${yearRange.min}〜${yearRange.max}の西暦を入力してください。`;
    return;
  }
  if (year !== currentYear && !(await confirmDiscard())) return;
  addYearOption(year);
  if (year !== currentYear) showYear(year);
}

// 保存データの inputs を画面に戻す。画面専用のチェック（配偶者あり等）は値から復元する。
const NUMBER_FIELDS = [
  "salary", "social_insurance", "spouse_salary", "dependents_young", "dependents_teen",
  "dependents_specific", "dependents_general", "dependents_senior", "medical_paid",
  "medical_reimbursed", "life_general_new", "life_general_old", "life_care", "life_annuity_new",
  "life_annuity_old", "quake_premium", "quake_old_long", "loan_balance", "loan_limit",
  "loan_rate_pct", "donated", "pref_rate_pct", "city_rate_pct", "res_social_insurance", "res_life_deduction",
  "res_quake_deduction",
];
const CHECK_FIELDS = [
  "spouse_senior", "spouse_young_dependent", "special_disabled_household", "health_checkup_done",
];

function applyInputs(inp) {
  for (const name of NUMBER_FIELDS) {
    if (inp[name] === undefined || inp[name] === null) continue;
    if (typeof inp[name] !== "number") throw new Error(`${name} が数値ではありません。`);
    els[name].value = String(inp[name]);
  }
  for (const name of CHECK_FIELDS) {
    if (typeof inp[name] === "boolean") els[name].checked = inp[name];
  }
  if (inp.medical_mode !== undefined) {
    const radio = [...els.medical_mode].find((r) => r.value === inp.medical_mode);
    if (!radio) throw new Error("医療費控除の種類が正しくありません。");
    radio.checked = true;
  }
  els.has_spouse.checked = inp.spouse_salary !== undefined && inp.spouse_salary !== null;
  els.social_manual.checked = inp.social_insurance !== undefined && inp.social_insurance !== null;
  els.has_loan.checked = (inp.loan_balance || 0) > 0 || (inp.loan_limit || 0) > 0;
  els.res_manual.checked = ["res_social_insurance", "res_life_deduction", "res_quake_deduction"].some(
    (k) => inp[k] !== undefined && inp[k] !== null,
  );
}

// 以前の「1年分だけの JSON」を、その年の未保存の入力として画面に取り込む
async function importFile(file) {
  try {
    const data = JSON.parse(await file.text());
    const inp = data && data.inputs;
    if (!inp || typeof inp !== "object" || !Number.isInteger(inp.year)) throw new Error("形式が正しくありません。");
    if (inp.year < yearRange.min || inp.year > yearRange.max) throw new Error(`対応していない年です: ${inp.year}`);
    if (!(await confirmDiscard())) return;
    addYearOption(inp.year);
    showYear(inp.year);
    const before = baseline;
    form.reset();
    els.year.value = String(inp.year);
    applyInputs(inp);
    baseline = before;
    schedule();
  } catch (e) {
    showError(`ファイルを読み込めませんでした。${e.message}`);
  }
}

function schedule() {
  updateVisibility();
  updateSaveStatus();
  clearTimeout(timer);
  timer = setTimeout(recalc, 150);
}

async function init() {
  const res = await fetch("/api/data");
  const data = await res.json();
  savedData = data.saved;
  yearRange = { min: data.min_year, max: data.max_year };
  data.years.forEach(addYearOption);

  // 年の切り替えは入力の変更とは別に扱う（確認が済むまで再計算しない）
  els.year.addEventListener("input", (e) => e.stopPropagation());
  els.year.addEventListener("change", (e) => {
    e.stopPropagation();
    switchYear(Number(els.year.value));
  });
  document.getElementById("add-year").addEventListener("click", addYear);

  const dialog = document.getElementById("confirm");
  document.getElementById("confirm-ok").addEventListener("click", () => dialog.close("ok"));
  document.getElementById("confirm-cancel").addEventListener("click", () => dialog.close(""));

  form.addEventListener("input", schedule);
  form.addEventListener("change", schedule);
  form.addEventListener("submit", (e) => e.preventDefault());
  document.getElementById("save").addEventListener("click", save);
  const picker = document.getElementById("load-file");
  document.getElementById("load").addEventListener("click", () => picker.click());
  picker.addEventListener("change", () => {
    if (picker.files[0]) importFile(picker.files[0]);
    picker.value = ""; // 同じファイルを続けて選べるようにする
  });

  showYear(data.default);
  if (data.error) {
    const el = document.getElementById("year-error");
    el.textContent = data.error;
    el.hidden = false;
  }
}

init().catch(() => showError("サーバーに接続できません。起動中のウィンドウを確認してください。"));
