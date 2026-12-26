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
REPRESENT THE INDEPENDENT CHOICES!!
DERIVE THEIR CONSEQUENCES!!!

MAKE THE OPERATION ESTABLISH WHAT THE CALLER
WOULD OTHERWISE HAVE TO ENSURE!!!

VALIDATE WHAT ENTERS!
CARRY FORWARD WHAT REMAINS TRUE!
REESTABLISH WHAT CAN CHANGE!

WORK BACKWARD FROM EVERY SUBSEQUENT USE!!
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

Leave one decision open. Substitute a possible answer into the requirements.
What becomes impossible, forced or still open? Make the operation compute
the forced consequences. Repeat with what remains, preserving who chooses
what and when. Where choices belong to independent callers, establish their
required relationship where they meet.

Split three jobs between A and B. Each job needs exactly one worker and
both must participate. Tentatively assign the next job. Count the workers
still without work. Each needs one more job and either can do any job, so
the assignment is feasible exactly when that count is at most the number
of jobs left. After `AA` the third job must go to B. After `AB` either
worker can take it.

A scheduler asked for any valid schedule can always return `ABA`. An editor
promising every feasible assignment must also let the user choose `ABB`.
Checking only completed schedules misses that lost choice. In both cases
derive each worker's roster from the assignments.

If two histories look identical now, try the same next operation on both.
If it must produce different results, preserve the distinction before it
disappears or recover it in time. Offer a move only if one strategy can
meet the remaining obligations for every permitted response using the
facts, resources and authority available at each decision.

Follow the result through the next permitted call and through failure.
Distinguish what composition guarantees, what input checks establish and
what must still be true at the point of use. Test the contract against the
purpose and the implementation against the contract.

Which requirement would fail if you removed this mechanism, restriction
or caller duty? Keep a local fix when it covers every permitted path.
Apply this directly within the requested scope, without reciting the
passage or adding a separate report.
