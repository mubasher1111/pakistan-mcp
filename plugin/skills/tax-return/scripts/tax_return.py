"""Prepare a Pakistani SALARIED individual's income tax return and wealth statement.

Reads a JSON file of the person's figures (see ../example.json), and prints:
  - the tax computation for the tax year (FBR salaried slabs), tax already deducted,
    and the balance payable or refundable;
  - the wealth statement reconciliation: change in net assets vs. money in minus money out,
    and the unreconciled amount, which must be 0 before IRIS lets you submit.

    python tax_return.py data.json          # Markdown summary
    python tax_return.py data.json --json   # JSON

Standard library only. Estimates for planning; not tax advice.
"""
import json
import sys
from decimal import ROUND_HALF_UP, Decimal

# FBR salaried slabs by FISCAL year (July-June). Same data as the pakistan-toolkit npm package
# (src/tax.js), checked against it by test/tax-return-script.test.js.
SLABS = {
    "2024-25": {"tax_year": 2025, "slabs": [
        (600_000, 0, "0", 0), (1_200_000, 0, "0.05", 600_000), (2_200_000, 30_000, "0.15", 1_200_000),
        (3_200_000, 180_000, "0.25", 2_200_000), (4_100_000, 430_000, "0.30", 3_200_000),
        (None, 700_000, "0.35", 4_100_000)], "surcharge": (10_000_000, "0.10")},
    "2025-26": {"tax_year": 2026, "slabs": [
        (600_000, 0, "0", 0), (1_200_000, 0, "0.01", 600_000), (2_200_000, 6_000, "0.11", 1_200_000),
        (3_200_000, 116_000, "0.23", 2_200_000), (4_100_000, 346_000, "0.30", 3_200_000),
        (None, 616_000, "0.35", 4_100_000)], "surcharge": (10_000_000, "0.09")},
    "2026-27": {"tax_year": 2027, "slabs": [
        (600_000, 0, "0", 0), (1_200_000, 0, "0.01", 600_000), (2_200_000, 6_000, "0.11", 1_200_000),
        (3_200_000, 116_000, "0.20", 2_200_000), (4_100_000, 316_000, "0.25", 3_200_000),
        (5_600_000, 541_000, "0.29", 4_100_000), (7_000_000, 976_000, "0.32", 5_600_000),
        (None, 1_424_000, "0.35", 7_000_000)], "surcharge": None},
}
FISCAL_BY_TAX_YEAR = {v["tax_year"]: k for k, v in SLABS.items()}
ONE = Decimal("1")


def rs(x):
    return Decimal(x).quantize(ONE, rounding=ROUND_HALF_UP)


def amount(value, where):
    try:
        d = Decimal(str(value).replace(",", ""))
    except Exception:
        raise ValueError(f"{where}: {value!r} is not a number") from None
    if d < 0:
        raise ValueError(f"{where}: amounts can't be negative")
    return d


def items(lst, where):
    """[{"what": "...", "amount": 123}] -> list of (what, Decimal)."""
    out = []
    for i, it in enumerate(lst or []):
        if not isinstance(it, dict) or "amount" not in it:
            raise ValueError(f'{where}[{i}] needs "what" and "amount"')
        out.append((str(it.get("what") or f"{where} {i + 1}"), amount(it["amount"], f"{where}[{i}]")))
    return out


def salary_tax(taxable, fiscal):
    table = SLABS[fiscal]
    for upto, fixed, rate, over in table["slabs"]:
        if upto is None or taxable <= upto:
            base = Decimal(fixed) + Decimal(rate) * (taxable - over)
            break
    sur = Decimal(0)
    if table["surcharge"] and taxable > table["surcharge"][0]:
        sur = base * Decimal(table["surcharge"][1])
    return base, sur


def prepare(data):
    notes = []
    try:
        tax_year = int(data["tax_year"])
    except (KeyError, TypeError, ValueError):
        raise ValueError('"tax_year" is required, e.g. 2026 for July 2025 - June 2026') from None
    if tax_year not in FISCAL_BY_TAX_YEAR:
        raise ValueError(f"Tax year {tax_year} isn't supported. Supported: "
                         f"{', '.join(str(y) for y in sorted(FISCAL_BY_TAX_YEAR))}")
    fiscal = FISCAL_BY_TAX_YEAR[tax_year]

    sal = data.get("salary") or {}
    given = [k for k in ("annual", "monthly", "periods") if k in sal]
    if len(given) != 1:
        raise ValueError('"salary" needs exactly one of "annual", "monthly" or "periods"')
    if "periods" in sal:
        months, salary = 0, Decimal(0)
        for i, p in enumerate(sal["periods"]):
            m = int(p.get("months", 0))
            if m < 1:
                raise ValueError(f"salary.periods[{i}]: months must be 1-12")
            months += m
            salary += m * amount(p.get("monthly"), f"salary.periods[{i}].monthly")
        if months > 12:
            raise ValueError(f"salary periods add up to {months} months; a tax year has 12")
    elif "monthly" in sal:
        salary = amount(sal["monthly"], "salary.monthly") * 12
    else:
        salary = amount(sal["annual"], "salary.annual")
    salary += amount(sal.get("bonus", 0), "salary.bonus")
    other = amount(data.get("other_income", 0), "other_income")
    taxable = salary + other
    share = (salary / taxable * 100) if taxable else Decimal(100)
    if other > 0 and salary <= taxable * Decimal("0.75"):
        raise ValueError(f"Salary is {share:.2f}% of taxable income. Salaried slabs apply only when salary is MORE "
                         "than 75% of taxable income, so the non-salaried slabs apply. This tool covers "
                         "salaried returns only: see a tax adviser.")

    base, sur = salary_tax(taxable, fiscal)
    tax = rs(base + sur)
    deducted = items((data.get("tax_deducted") or {}).get("items"), "tax_deducted.items")
    deducted_total = sum((a for _, a in deducted), Decimal(0))
    balance = tax - rs(deducted_total)
    status = "payable" if balance > 0 else "refundable" if balance < 0 else "settled"

    result = {
        "tax_year": tax_year,
        "period": f"1 July {tax_year - 1} - 30 June {tax_year}",
        "fiscal_year": fiscal,
        "income": {"salary": float(rs(salary)), "other_income": float(rs(other)), "taxable": float(rs(taxable)),
                   "salary_share_percent": float(share.quantize(Decimal("0.01")))},
        "tax": {"base": float(rs(base)), "surcharge": float(rs(sur)), "total": float(tax),
                "deducted": [{"what": w, "amount": float(rs(a))} for w, a in deducted],
                "deducted_total": float(rs(deducted_total)), "balance": float(balance), "status": status},
        "notes": notes,
    }

    w = data.get("wealth")
    if w:
        opening = Decimal(str(w.get("opening_net_assets", 0)).replace(",", ""))  # may be negative
        assets = items(w.get("assets"), "wealth.assets")
        liabilities = items(w.get("liabilities"), "wealth.liabilities")
        inflows = items(w.get("other_inflows"), "wealth.other_inflows")
        expenses = items(w.get("personal_expenses"), "wealth.personal_expenses")
        outflows = items(w.get("other_outflows"), "wealth.other_outflows")
        closing = sum((a for _, a in assets), Decimal(0)) - sum((a for _, a in liabilities), Decimal(0))
        change = closing - opening
        money_in = taxable + sum((a for _, a in inflows), Decimal(0))
        # Tax deducted at source never reached the person's pocket, so it counts as money out.
        money_out = deducted_total + sum((a for _, a in expenses), Decimal(0)) + sum((a for _, a in outflows), Decimal(0))
        unreconciled = rs(change - (money_in - money_out))
        result["wealth"] = {
            "opening_net_assets": float(rs(opening)),
            "assets_total": float(rs(sum((a for _, a in assets), Decimal(0)))),
            "liabilities_total": float(rs(sum((a for _, a in liabilities), Decimal(0)))),
            "closing_net_assets": float(rs(closing)),
            "change_in_net_assets": float(rs(change)),
            "money_in": float(rs(money_in)),
            "money_out": float(rs(money_out)),
            "personal_expenses_total": float(rs(sum((a for _, a in expenses), Decimal(0)))),
            "unreconciled": float(unreconciled),
            "reconciled": unreconciled == 0,
        }
        if unreconciled > 0:
            notes.append(f"Net assets grew Rs {unreconciled:,} MORE than income minus spending explains. Usually: a "
                         "receipt not entered (gift, inheritance, loan taken, sale of an asset, foreign remittance), "
                         "or an asset over-valued or counted twice.")
        elif unreconciled < 0:
            notes.append(f"Rs {-unreconciled:,} is unaccounted for: net assets grew LESS than income minus spending. "
                         "Usually: personal expenses under-stated, cash in hand or a bank balance missing, or a "
                         "gift given / loan repaid not entered.")
    return result


def fmt(x):
    return f"Rs {x:,.0f}"


def to_markdown(r):
    t, i = r["tax"], r["income"]
    out = [f"## Tax year {r['tax_year']} ({r['period']}, FBR salaried slabs FY{r['fiscal_year']})", "",
           "| | Amount |", "|---|---:|",
           f"| Salary income | {fmt(i['salary'])} |"]
    if i["other_income"]:
        out.append(f"| Other income (normal rates) | {fmt(i['other_income'])} |")
        out.append(f"| Salary share of taxable income | {i['salary_share_percent']:g}% |")
    out += [f"| **Taxable income** | **{fmt(i['taxable'])}** |",
            f"| Tax on taxable income | {fmt(t['base'])} |"]
    if t["surcharge"]:
        out.append(f"| Surcharge | {fmt(t['surcharge'])} |")
    out.append(f"| **Total tax** | **{fmt(t['total'])}** |")
    for d in t["deducted"]:
        out.append(f"| Less: {d['what']} | ({fmt(d['amount'])}) |")
    label = {"payable": "**Still payable**", "refundable": "**Refundable**", "settled": "**Balance**"}[t["status"]]
    out.append(f"| {label} | **{fmt(abs(t['balance']))}** |")
    if "wealth" in r:
        w = r["wealth"]
        out += ["", "## Wealth statement check", "", "| | Amount |", "|---|---:|",
                f"| Net assets at 30 June {r['tax_year']} (assets {fmt(w['assets_total'])} - liabilities "
                f"{fmt(w['liabilities_total'])}) | {fmt(w['closing_net_assets'])} |",
                f"| Net assets last year | {fmt(w['opening_net_assets'])} |",
                f"| **Increase in net assets** | **{fmt(w['change_in_net_assets'])}** |",
                f"| Money in (income + other receipts) | {fmt(w['money_in'])} |",
                f"| Money out (tax deducted + personal expenses + other) | ({fmt(w['money_out'])}) |",
                f"| **Should equal** | **{fmt(w['money_in'] - w['money_out'])}** |",
                f"| **Unreconciled** | **{fmt(w['unreconciled'])}** {'✅' if w['reconciled'] else '❌'} |"]
    for n in r["notes"]:
        out.append(f"\n> {n}")
    out.append("\n_Estimate for planning, not tax advice. IRIS is the final word._")
    return "\n".join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            data = json.load(f)
        r = prepare(data)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    out = json.dumps(r, indent=2, ensure_ascii=False) if "--json" in argv else to_markdown(r)
    sys.stdout.buffer.write((out + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
