// The tax-return skill ships a Python script with its own copy of the FBR slabs, so it works in
// Claude.ai without Node. These tests run it and check every number against pakistan-toolkit.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { calculateSalaryTax } from 'pakistan-toolkit';

const SCRIPT = fileURLToPath(new URL('../plugin/skills/tax-return/scripts/tax_return.py', import.meta.url));
const EXAMPLE = fileURLToPath(new URL('../plugin/skills/tax-return/example.json', import.meta.url));
const PY = ['python3', 'python'].find((p) => spawnSync(p, ['--version']).status === 0);
const dir = mkdtempSync(join(tmpdir(), 'taxret-'));

function run(data, ...flags) {
  const file = join(dir, `d${Math.random().toString(36).slice(2)}.json`);
  writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
  const r = spawnSync(PY, [SCRIPT, file, '--json', ...flags], { encoding: 'utf8' });
  return r.status === 0 ? JSON.parse(r.stdout) : { error: JSON.parse(r.stderr).error, status: r.status };
}

const skip = PY ? false : 'python not installed';

test('python script matches pakistan-toolkit for every year and many incomes', { skip }, () => {
  const incomes = [0, 600_000, 600_001, 900_000, 1_200_000, 1_850_000, 2_200_000, 2_400_000, 3_200_000,
    3_650_000, 4_100_000, 5_000_000, 5_600_000, 6_800_000, 7_000_000, 9_999_999, 10_000_001, 12_000_000, 25_000_000];
  for (const [taxYear, fy] of [[2025, '2024-25'], [2026, '2025-26'], [2027, '2026-27']]) {
    for (const annual of incomes) {
      const py = run({ tax_year: taxYear, salary: { annual } });
      const js = calculateSalaryTax({ annualIncome: annual, year: fy });
      assert.equal(py.tax.total, Math.round(js.annualTax), `${fy} ${annual}`);
      assert.equal(py.fiscal_year, fy);
    }
  }
});

test('example: payable balance and a reconciled wealth statement', { skip }, () => {
  const file = EXAMPLE;
  const r = JSON.parse(spawnSync(PY, [SCRIPT, file, '--json'], { encoding: 'utf8' }).stdout);
  assert.equal(r.tax.total, 162000);
  assert.equal(r.tax.balance, 2200);
  assert.equal(r.tax.status, 'payable');
  assert.equal(r.wealth.closing_net_assets, 2800200);
  assert.equal(r.wealth.unreconciled, 0);
  assert.equal(r.wealth.reconciled, true);
});

test('unreconciled gaps are explained in both directions', { skip }, () => {
  const base = { tax_year: 2026, salary: { annual: 1_200_000 }, tax_deducted: { items: [{ what: 'salary', amount: 6000 }] } };
  const short = run({ ...base, wealth: { opening_net_assets: 0, assets: [{ what: 'bank', amount: 100000 }],
    personal_expenses: [{ what: 'home', amount: 1_000_000 }] } });
  // in 1,200,000 - out 1,006,000 = 194,000 expected; actual +100,000 -> -94,000
  assert.equal(short.wealth.unreconciled, -94000);
  assert.match(short.notes[0], /unaccounted/);
  const over = run({ ...base, wealth: { opening_net_assets: 0, assets: [{ what: 'bank', amount: 300000 }],
    personal_expenses: [{ what: 'home', amount: 1_000_000 }] } });
  assert.equal(over.wealth.unreconciled, 106000);
  assert.match(over.notes[0], /MORE/);
});

test('mid-year salary change, bonus, other income and refund', { skip }, () => {
  const r = run({ tax_year: 2027, salary: { periods: [{ months: 6, monthly: 150000 }, { months: 6, monthly: 200000 }], bonus: 300000 },
    tax_deducted: { items: [{ what: 'salary', amount: 160000 }] } });
  assert.equal(r.tax.total, 156000);
  assert.equal(r.tax.balance, -4000);
  assert.equal(r.tax.status, 'refundable');
  const mixed = run({ tax_year: 2027, salary: { annual: 2_000_000 }, other_income: 400_000 });
  assert.equal(mixed.tax.total, 156000);
  assert.equal(mixed.income.salary_share_percent, 83.33);
});

test('clear errors', { skip }, () => {
  assert.match(run({ tax_year: 2026, salary: { annual: 1_000_000 }, other_income: 1_000_000 }).error, /more than 75%|MORE\s+than 75%/i);
  assert.match(run({ tax_year: 2020, salary: { annual: 1 } }).error, /isn't supported/);
  assert.match(run({ salary: { annual: 1 } }).error, /tax_year/);
  assert.match(run({ tax_year: 2026, salary: { annual: 1, monthly: 1 } }).error, /exactly one/);
  assert.match(run({ tax_year: 2026, salary: { periods: [{ months: 8, monthly: 1 }, { months: 5, monthly: 1 }] } }).error, /13 months/);
  assert.match(run({ tax_year: 2026, salary: { annual: -5 } }).error, /negative/);
  assert.match(run('{not json').error, /Expecting/);
});
