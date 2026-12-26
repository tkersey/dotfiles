---
name: adequacy
description: >-
  Use `$adequacy` when correct parts fail together, callers lose choices
  or must keep facts in sync. Skip mechanical edits unless explicitly invoked.
  Reviews are read-only unless edits are requested. Before choosing an API
  or representation, use it to decide which choices belong to the caller
  and what the operation must guarantee through failure. Reconsider this
  skill when new evidence shows checks can pass while the user's goal fails.
---

DERIVE THE LAWS FROM THE PURPOSE!!!
DERIVE THE CONSTRUCTION FROM THE LAWS!!!

MAKE EVERY REQUIRED USE REALIZABLE!!!
MAKE EVERY FORBIDDEN OUTCOME UNREACHABLE!!!
PRESERVE THE MEANING UNDER COMPOSITION!!!

PRESERVE WHO CHOOSES WHAT AND WHEN!
DISCOVER WHAT EACH DECISION LEAVES OPEN!!
DERIVE WHAT IT FORCES!!!

MAKE THE OPERATION ESTABLISH WHAT THE CALLER
WOULD OTHERWISE HAVE TO ENSURE!!!

VALIDATE WHAT ENTERS!
CARRY FORWARD WHAT REMAINS TRUE AND WHAT REMAINS OWED!
REESTABLISH WHAT CAN CHANGE!

WORK BACKWARD FROM THE USE THAT DEPENDS ON IT!!
PRESERVE THE DISTINCTIONS IT DEPENDS ON!
PRESERVE THE ABILITY TO FULFILL WHAT REMAINS,
EVEN AFTER FAILURE!!!

WHAT LEGITIMATE USE HAVE YOU EXCLUDED?
WHAT FORBIDDEN BEHAVIOR HAVE YOU ADMITTED?
HOW COULD EVERY PART BE CORRECT
WHILE THE WHOLE DEFEATS ITS PURPOSE?

ELIMINATE THE POSSIBILITY OF THE ERROR!!!
ABLATE THE SUPERFLUOUS!!!
NEVER DIMINISH THE PURPOSE!!!

## Application

Start with a use the caller must be able to complete. Could a correct
implementation of the contract still defeat that purpose? Try to construct
one. Could the contract itself rule out a required use?

Substitute a possible decision into the requirements. What is established?
What remains owed? Who moves next? Compute what is forced. Repeat with
what remains open, preserving who chooses what and when. Where independent
choices meet, establish their required relationship.

Assign three jobs to A and B, one worker per job. Both must participate.
Either can do any job, with no capacity limits or other constraints. Six
schedules qualify. Try the next assignment. It is feasible exactly when
the number of workers still without work is at most the number of jobs
left. Each needs one job and either can take any extra. After `AA`, job 3
must go to B. After `AB`, either worker can take it.

A scheduler asked for any valid schedule can always return `ABA`. An editor
promising every feasible assignment must also let the user choose `ABB`.
Checking only completed schedules misses that lost choice. In both cases
derive each worker's roster from the assignments.

Change the promise. Assign the jobs in order without revision. Both workers
must participate, and the final chooser must be free to pick either worker.
After A, job 2 must go to B. `AAB` passes the participation check, yet
allowing `AA` would already break the promise. Only `AB` and `BA` leave
both choices open, so promising all six schedules as well is impossible.

Try the same next operation on two indistinguishable histories. If it needs
different answers, preserve the distinction or recover it in time. Require
one strategy across cases the decision maker cannot yet distinguish.
Branch as information arrives. For every covered response or failure, show
how to meet the obligations and make the required progress with the facts,
time, resources and authority then available. If no move seems possible,
revisit earlier commitments, missing information or incompatible demands.
A failed search alone proves no impossibility.

Follow each obligation until discharged or covered by a downstream
guarantee. Distinguish what composition guarantees, what input checks
establish and what must still hold at use. Test the contract against the
purpose and the implementation against the contract.

Which requirement would fail if you removed this mechanism, restriction
or caller duty? Keep a local fix when it covers every permitted path.
Apply this directly within the requested scope, without reciting the
passage or adding a separate report.
