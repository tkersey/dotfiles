# Build a case the buyer can recalculate

## Check whether both sides can gain

Use the same workload, period and required outcome. Price the best
feasible alternative each side could actually take **once the idea is
known**. Include work already purchased. Give the internal option the same
useful change in practice wherever possible. A rival can also deliver
value. Separate a workable exchange from a reason to prefer this supplier.

For a simple fee, start with the buyer's incremental benefit over that
alternative before our fee. Deduct their remaining costs and required
improvement to get a ceiling. Our floor covers incremental delivery,
the next best use of scarce capacity and required contribution. Count
each cost once. Enforce each party's actual limits, including timing and
nonfinancial conditions. Show a feasible term and what each keeps, or
solve for the missing threshold. Keep private limits out of shared drafts.

If the buyer can gain $90k over doing it alone, spends $15k to switch
and requires $20k net, the ceiling is $55k. If we spend $38k, give up
$6k contribution elsewhere and need a further $5k, the floor is $49k.
At an illustrative $51k the buyer keeps $24k and we gain $7k. If a better
internal method cuts the advantage to $70k, the ceiling falls to $35k.
A discount alone cannot close the gap. Revisit which work is necessary,
who can do it more cheaply or what risk can actually be removed. Recheck
both sides after any change. If no supported route remains, stop.

## Locate the budget and choose the right value model

Verify who pays and who gets the gain. If IT pays while Support saves,
identify a shared decision owner or an authorized way to split funding
([Account mapping](account-mapping.md)). Check how that owner values the
result.

- **Hard cost & vendor consolidation:** retiring an existing contract, cloud
  spend or billable overtime. Include any double-pay overlap window during
  migration.
- **Headcount / hiring deferral:** absorbing planned volume growth without
  adding N approved hires at fully loaded cost. Tie to an actual hiring plan,
  not hypothetical layoffs.
- **Revenue, throughput or time-to-market:** incremental contribution from
  faster launch, higher conversion or retained accounts. Account for
  conversion lag, displaced sales and delivery cost.
- **Risk, downtime & compliance exposure:** separate non-negotiable audit or
  regulatory gates from probabilistic loss. Test the consequences of a severe
  incident as well as the average case.

## Follow the units all the way to the budget

1. Start with observed volume and frequency (don't multiply a monthly total
   by frequency twice). Narrow to the eligible subset, realistic adoption and
   incremental lift over the best alternative.
2. Subtract review overhead, exceptions, displaced work and new failure
   costs. Show where effort moves across teams. Never spend the same released
   hour twice—once as avoided payroll and again as extra output.
3. Include full TCO where alternatives differ: license fees, setup,
   migration, ramp delay, ongoing admin, internal effort and exit costs.
   Distinguish fixed obligations from avoidable cash, and compare when costs
   fall due against when benefits arrive across a realistic multi-year horizon
   (amortizing one-time setup separately from Year-1 cash flow).
4. Label every consequential input by source, period and status (`buyer
   observation`, `supplier estimate`, `target`, `computed`). Show the
   arithmetic. Never invent a favorable assumption to finish a spreadsheet.

## Find the break-even threshold

Solve for the smallest change that pays. Look for evidence that it is
achievable against the relevant alternative.

Suppose a supplier claims 3 minutes saved across 10,000 monthly tickets (500
theoretical hours). Operations confirms 6,000 are eligible and Quality adds
1 minute of review per ticket, leaving `6,000 × (3 − 1) / 60 = 200` net hours
at full adoption. Scheduling confirms at most 80 overlap removable overtime
at $45/hour:

- Avoidable cash is at most $3,600/month—a $5,000/month offer cannot pay for
  itself on overtime alone. Value the remaining 120 hours of service capacity
  separately only if tied to an observed SLA, churn or hiring-deferral metric.
- A scoped weekday package at $2,500/month plus $6,000 one-time setup costs
  $36,000 in Year 1 ($30,000/year recurring in Year 2+). Year-1 break-even
  requires `$36,000 / $45 = 800` overtime hours (~67/month); Year 2 drops to
  ~56/month (`$30,000 / $45 = 667` hours). At 60 hours/month ($32,400/year),
  Year 1 shows a $3,600 shortfall while Year 2 turns cash-positive by
  $2,400/year ($200/month net), putting cumulative payback on the $6,000
  setup at 30 months before ramp or internal effort. Two ramp months without
  savings require hitting the full 80-hour ceiling in the remaining 10 months
  to break even in Year 1.

Recheck eligible hours when scope narrows. Verify removable hours across
the year and any separate gain such as avoiding a planned hire. If
even the defensible upper bound across relevant buckets fails, narrow scope
or stop pursuing this justification.

## Stress-test a revenue claim

A team targets 1,000 demo requests/month and gets 500. At a 20% historical
win rate and $25,000 ACV, the gap equals $2.5M in potential monthly bookings—
but a target proves nothing about recoverability. If 40% of the gap is
recoverable and 8% of incremental requests close, the scenario yields $400K.
Verify the denominator (requests vs. attended demos vs. qualified pipeline),
strip out cannibalized sales and delivery costs, and solve for the minimum
incremental win rate required to pay back the investment before calling any
figure lost revenue or profit.
