# Skill selection, investigator meta-evals, and trajectories

Load only when the evaluation targets skill discovery/routing, investigator
controller efficacy, or longitudinal learning/adaptation across multiple tasks.
Keep [evaluation.md](evaluation.md) active for comparison and confirmation rules.

## Skill selection and catalog routing

Sample requests **independently of observed skill loads**—include genuine
opportunities for the target skill, neighboring-skill opportunities, and
no-skill controls, allowing multiple valid routes. Separate explicit invocation
from implicit discovery. Compare the same opportunity set across catalogs,
tracking misses, false activations, abstentions, and neighbor displacement
(equal load counts can hide missed opportunities replaced by false loads).

Inspect the **actual rendered catalog** and competing descriptions—editing one
description can truncate or crowd out a neighbor. Trace selection end to end
through loading, use at the deciding step, effects, and final task outcome,
including successes without the skill and failures after correct selection.
Keep repeated choices within one agent distinct from independent assignments.

Compare outcomes under the **assigned catalog versions** across the same full
request set: filtering post-hoc to runs that opened the skill introduces
selection bias. Because an unopened skill still exposes its description, vary
descriptions with bodies fixed—or bodies under identical delivery—when that
distinction matters, and keep forced loading separate from ordinary use. If
an author receives both requests and execution traces, hold requests fixed and
vary trace access to isolate trace value; otherwise credit the bundle.

## Investigating the investigator

When comparing investigation controllers themselves (including revisions to
Cybernating), compare complete end-to-end investigations under equal starting
evidence access, authority, model policy, tools, and budgets. Withhold answer
keys and let each investigator choose its own observations.

Judge whether each investigator located the deciding evidence, ruled out
misleading explanations, preserved valid alternatives, reached a justified
disposition within scope, and avoided wasted work—including total investigation
cost. Assess the resulting target artifact separately: identical final target
scores can follow either a sound diagnosis or a lucky guess.

## Cumulative adaptation across trajectories

When the accepted question concerns learning, memory retention, reusable tools,
or improvement across recurring work, evaluate **trajectories** rather than
isolated single tasks.

Freeze comparable initial state, ordered task exposure, available feedback,
authority, resource bounds, and an independent evaluator; allow intermediate
state and retained capabilities to diverge as consequences of each arm. Keep
future tasks and oracle answers inaccessible until their scheduled exposure.
Include independent future transfer cases—and misleadingly similar
**inapplicable** controls—to separate genuine capability reuse from replaying a
prior answer. Report encountered and transfer performance separately.

Account for full lifecycle cost: discovery, construction, failed attempts,
retention, retrieval, revalidation, execution, and later reuse—not merely warm
marginal cost or artifact counts. Compare supported outcomes at matched
resource exposure (or total cost at matched outcomes). When discovery fails or
its value is uncertain, run a **supplied adequate capability** as a separate
control to distinguish opportunity from autonomous discovery; never credit a
supplied procedure as independent discovery.
