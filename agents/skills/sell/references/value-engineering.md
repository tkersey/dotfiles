# Build a case the buyer can recalculate

Which comparison would actually change the decision? Compare our offer against
the customer's best feasible alternative—status quo, internal build or rival
vendor—using the same population, workload and time horizon on both sides.
Separate the total cost of the problem from the portion this change can
credibly prevent.

## Choose the right value model and align the budget pocket

Enterprise CFOs rarely fund software on direct payroll cuts alone. Pick the
value bucket that matches how this buyer actually allocates budget, and verify
**which cost center pays vs. which cost center captures the gain** (pocket
mismatch kills mathematically sound ROI when IT funds a license whose benefit
accrues solely to Support or Sales; align on the funding owner's metric or
split funding via [Account mapping](account-mapping.md)):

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
  regulatory gates from probabilistic loss. CFOs care about tail risk and
  audit survivability, not fragile expected-value guesses.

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

## Win conviction with break-even thresholds, not aggressive guesses

Instead of defending a rosy point estimate that invites skepticism, **solve
for the break-even threshold** and ask whether the buyer believes they can
clear that floor comfortably.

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

The next deciding fact is verified removable hours across the year (and
whether a second value bucket—such as avoiding one planned hire—applies). If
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
