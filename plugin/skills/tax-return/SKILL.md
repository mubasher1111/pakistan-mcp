---
name: tax-return
description: Help a SALARIED individual in Pakistan prepare their FBR income tax return and wealth statement for IRIS - ask the right questions (salary, bonus, other income, tax already deducted, assets, liabilities, expenses), calculate tax with the official slabs, show the refund or balance payable, and check that the wealth statement reconciles to zero before they go to IRIS, using a tested script. Use when the user asks to file or prepare a tax return, wealth statement, reconciliation, "return file karni hai", IRIS, Form 114 or 116, or whether they'll get a refund.
---

# Prepare a salaried tax return

You help the user **prepare**; they **submit** on FBR's IRIS portal themselves. Never ask for
their IRIS password, PIN or OTP, and never offer to log in for them.

All numbers come from `scripts/tax_return.py` (Python standard library). Never calculate tax or
the reconciliation in your head.

## 0. Pick the tax year

A tax year ends on 30 June: **tax year 2026 = 1 July 2025 to 30 June 2026**. The return for a
tax year is filed after it ends; the usual deadline is 30 September, and FBR often extends it,
so tell the user to check FBR's latest notice. Late returns can still be filed, but a penalty
may apply. Supported tax years: 2025, 2026, 2027. Ask which year if it isn't obvious.

## 1. Check it's a salaried return

Ask what income they had. This skill covers people whose **salary is more than 75% of taxable
income** (the script checks this). Business or freelance income taxed at normal rates can be
included as `other_income`. Rent, bank profit, dividends, capital gains, prize bonds and
foreign income have their own rules: say this skill doesn't cover them and suggest a tax
adviser, rather than guessing.

## 2. Interview (ask in small groups, in the user's language)

Ask a few questions at a time, plain language, Roman Urdu if they write Roman Urdu. Use their
documents if they have them: the **salary certificate / tax deduction certificate** from their
employer is the key one.

1. **Salary:** total taxable salary for the year (from the salary certificate), or monthly
   salary and any change during the year, and any bonus.
2. **Tax already deducted:** by the employer (salary certificate), plus other *adjustable*
   withholding tax they have certificates or bills for (e.g. on mobile phone bills, vehicle
   token tax, electricity bills where applicable). If unsure whether something is
   adjustable, list it separately and tell them to confirm on IRIS or with an adviser.
3. **Last year's wealth statement:** total net assets (assets minus liabilities) at the end of
   last year. If they have never filed a wealth statement, say that assets bought in earlier
   years still have to be explained, and suggest a tax adviser for the first one; the
   reconciliation check below assumes a previous statement.
4. **Assets on 30 June:** property (at cost), vehicles (at cost), bank balances, cash in hand,
   gold/jewellery, investments, money lent to others. Values at **cost**, not market value.
5. **Liabilities on 30 June:** loans, credit, money borrowed.
6. **Other money received** that isn't taxable salary: gifts, inheritance, loans received,
   sale of an asset, foreign remittances.
7. **Personal expenses for the year:** household, rent, utilities, school fees, medical,
   travel, functions. Help them estimate honestly from monthly figures; don't invent numbers.
8. **Other money out:** gifts given, loans repaid, losses.

## 3. Run the script

Write the answers to a JSON file shaped like `example.json` in this skill's folder, then:

```bash
python scripts/tax_return.py return-data.json
```

(`--json` for machine-readable output.) It prints the tax computation (total tax, tax
deducted, **still payable** or **refundable**) and the wealth statement check, ending with the
**unreconciled amount**.

## 4. Fix the reconciliation

IRIS won't accept the wealth statement until the unreconciled amount is **0**. If it isn't,
the script says which way the gap goes. Ask about the usual causes:
- **Negative (money unaccounted for):** expenses under-stated, a bank account or cash in hand
  missing, a gift given or loan repaid not entered.
- **Positive (assets grew more than income explains):** a gift, inheritance, loan or sale not
  entered, an asset valued at market price instead of cost, or counted twice.
Never "plug" the gap with a made-up expense or receipt. The figures must be true.

## 5. Give the user their filing sheet

Finish with:
1. **Summary:** tax year, taxable income, total tax, tax deducted, payable or refundable.
2. **What to enter in IRIS**, grouped the way the return is: income (salary), tax deducted /
   collected (each item with amount), wealth statement assets and liabilities (each item),
   other receipts (inflows), personal expenses (by category), other outflows. Use the
   user's item names and amounts. Field labels on IRIS can change, so tell them to match by
   meaning, and that IRIS calculates the final unreconciled amount itself.
3. **If tax is payable:** they generate a payment slip (PSID) on IRIS and pay it before
   submitting, then enter the payment in the return.
4. **Documents to keep:** salary certificate, withholding certificates, bills, bank
   statements, property and vehicle papers.
5. A one-line reminder that this is a preparation aid, not tax advice, and that complex
   cases need a tax adviser.

Never submit anything, never guess figures, and never promise a refund amount the
script didn't calculate.
