# Larkspur Valley Members' Cooperative: nightly and month-end batch

A small, made-up COBOL batch estate used as the demo input for the migration harness. Larkspur Valley
Members' Cooperative (LVMC) is a fictional credit cooperative. Its members hold one share/savings
account each and may have loans. The estate has 9 in-scope programs, 1 out-of-scope DB2 program,
3 record copybooks and 1 JCL member with 2 jobs.

All programs are fixed-format COBOL that compiles with GnuCOBOL 3.2 (`cobc -x -std=default`).
Files are LINE SEQUENTIAL and named by their DD name (`ASSIGN TO TXNIN` reads the file `TXNIN` in the
working directory). Money is held in USAGE DISPLAY decimals. Signed fields carry the sign as an
overpunch in the last byte.

## Jobs (`LVMCBAT.jcl`)

**NIGHTPST**, nightly member posting:

| step | program | reads | writes |
|---|---|---|---|
| STEP010 | TXNVALID | TXNIN = LVMC.TXN.DAILY | TXNGOOD = LVMC.TXN.VALID, TXNREJ = LVMC.TXN.REJECTS |
| STEP020 | TXNPOST | MEMBIN = LVMC.MEMBER.MASTER, TXNGOOD = LVMC.TXN.VALID | MEMBOUT = LVMC.MEMBER.POSTED, POSTLOG (sysout) |
| STEP030 | TXNSUMM | TXNGOOD = LVMC.TXN.VALID | SUMMRPT (sysout) |
| STEP040 | MEMBSYNC (via IKJEFT01, DB2) | MEMBIN = LVMC.MEMBER.POSTED | DB2 table LVMC.MEMBER_ACCOUNT |

**CYCLEEND**, month-end cycle (runs after NIGHTPST on the last business day):

| step | program | reads | writes |
|---|---|---|---|
| STEP010 | FEEASSES (CALLs FEECALC) | MEMBIN = LVMC.MEMBER.POSTED | MEMBOUT = LVMC.MEMBER.CYCLED, FEERPT (sysout) |
| STEP020 | STMTGEN (CALLs FEECALC) | MEMBIN = LVMC.MEMBER.CYCLED | STMTOUT = LVMC.STATEMENTS.PRINT |
| STEP030 | LOANAGE | LOANIN = LVMC.LOAN.MASTER | LOANOUT = LVMC.LOAN.AGED |
| STEP040 | LOANBILL | LOANIN = LVMC.LOAN.AGED | BILLOUT = LVMC.LOAN.BILLS |
| STEP050 | LOANSUMM | LOANIN = LVMC.LOAN.AGED | PORTRPT (sysout) |

The same dataset is sometimes known by different DD names in different steps. For example,
LVMC.MEMBER.POSTED is `MEMBOUT` in TXNPOST and `MEMBIN` in FEEASSES, and LVMC.LOAN.AGED is `LOANOUT` in
LOANAGE and `LOANIN` in LOANBILL. Data flow therefore has to be joined on the DSN, not the DD name.

## Copybooks

| copybook | layout | used by |
|---|---|---|
| `TXNREC.cpy` | member transaction, 30 bytes: member id, code D/W/C, amount 9(7)V99, branch, reference | TXNVALID, TXNPOST, TXNSUMM |
| `MEMBREC.cpy` | member master, 40 bytes: id, tier G/S/B, balance S9(7)V99, year-to-date fees, status A/C, name | TXNPOST, FEEASSES, STMTGEN, MEMBSYNC |
| `LOANREC.cpy` | loan, 40 bytes: loan id, member id, principal 9(7)V99, days late, rate code A/B/C/H, product | LOANAGE, LOANBILL, LOANSUMM |

## Programs

| program | lines | what it does | copybooks | files | calls |
|---|---|---|---|---|---|
| TXNVALID | 133 | validates branch transactions and splits them into good and rejected | TXNREC | TXNIN → TXNGOOD, TXNREJ | – |
| TXNPOST | 207 | balance-line posting of good transactions to the member master | MEMBREC, TXNREC | MEMBIN, TXNGOOD → MEMBOUT, POSTLOG | – |
| TXNSUMM | 146 | daily summary: totals per type, net cash flow, average deposit, card-network cost | TXNREC | TXNGOOD → SUMMRPT | – |
| FEECALC | 75 | **subprogram** (LINKAGE, `PROCEDURE DIVISION USING`): monthly fee and interest for one member | – | – | – |
| FEEASSES | 167 | charges fee and interest on active accounts, writes the cycled master and a fee register | MEMBREC | MEMBIN → MEMBOUT, FEERPT | `CALL 'FEECALC'` |
| STMTGEN | 142 | member statements with next month's projected fee, interest and balance | MEMBREC | MEMBIN → STMTOUT | `CALL 'FEECALC'` |
| LOANAGE | 164 | ages loans by days late and adds the late penalty to the principal | LOANREC | LOANIN → LOANOUT | – |
| LOANBILL | 148 | monthly loan interest and minimum payment, one bill line per loan | LOANREC | LOANIN → BILLOUT | – |
| LOANSUMM | 146 | loan portfolio report: principal per rate band, delinquent share, average and largest loan | LOANREC | LOANIN → PORTRPT | – |
| MEMBSYNC | 90 | **out of scope** (`EXEC SQL`): loads the posted master into DB2 | MEMBREC | MEMBIN → DB2 | – |

Every program writes its run counts to the job log (stdout) and sets RETURN-CODE (0 ok, 4 warnings,
8 serious, see each program's header). Every program that reads a file checks its numeric fields
with `IS NUMERIC` and counts records that fail the check as bad, instead of computing with them.

## Business rules (things a user might type as notes)

* Transactions: a withdrawal over **2,500.00** is rejected at validation ("OVER WITHDRAWAL LIMIT").
  Amounts of 10,000.00 or more are counted as large items.
* Overdraft limits by tier: **gold -500.00, saver -100.00, basic 0.00**. A withdrawal that would go
  below the limit is refused (NSF). Charges always post, even into overdraft. Deposits always post.
* Nothing posts to a **closed** account (status `C`). A balance may never exceed +/- 9,999,999.99.
* Monthly maintenance fee: gold none, saver **3.00 if the balance is under 1,000.00**, basic **4.50
  plus 0.25% of an overdrawn balance, capped at 35.00**. Unknown tier: 4.50 and RETURN-CODE 4.
* Monthly interest: gold 0.42%, saver 0.31%, basic 0.10% on a positive balance. On an overdrawn
  balance, **1.75% overdraft interest** is charged instead. Interest too large for the field
  (|interest| > 99,999.99) is not applied (RETURN-CODE 8 from FEECALC).
* All money rounding is ROUNDED (half away from zero), including for negative amounts.
* Loan aging buckets: current, 1-30, 31-60, 61-90, over 90 days late. Late penalty 0.50% / 1.25% /
  2.00% + 15.00 / 3.00% + 25.00 of the principal. **Hardship-plan loans (rate code H) pay half**, and
  no penalty is above 750.00. A penalty that would push the principal past 9,999,999.99 is not
  added (RETURN-CODE 8).
* Loan interest per month: band A 0.54%, B 0.79%, C 1.13%, hardship 0%, unknown band 1.50% (and
  flagged). Minimum payment = 2% of principal + interest, at least 25.00, never more than the
  payoff amount.
* Year-to-date fees wrap silently at 99,999.99 (PIC 9(5)V99, no ON SIZE ERROR). This is legacy
  behaviour that a faithful translation keeps.

## Expected shape of the migration

* Modules: **posting** (TXNVALID, TXNPOST, TXNSUMM), **member cycle** (FEECALC, FEEASSES, STMTGEN),
  **loans** (LOANAGE, LOANBILL, LOANSUMM). MEMBSYNC is reported as out of scope (`EXEC SQL`).
* Order: FEECALC before FEEASSES and STMTGEN (CALL). Data flows TXNVALID → TXNPOST/TXNSUMM,
  TXNPOST → FEEASSES (LVMC.MEMBER.POSTED) → STMTGEN (LVMC.MEMBER.CYCLED), LOANAGE → LOANBILL/LOANSUMM
  (LVMC.LOAN.AGED).
