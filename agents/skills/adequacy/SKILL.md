---
name: adequacy
description: >-
  Derive code from its purpose for correctness by construction. Use for
  `$adequacy` or when deciding what callers must be free to choose, what
  operations can guarantee, or what must survive composition and failure.
  Look for valid uses ruled out, invalid outcomes admitted, or checks that
  pass while the goal fails. Skip mechanical edits unless explicitly invoked.
  Keep reviews read-only unless edits are requested.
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

Start with a use the caller must be able to complete. What must the next
operation be able to rely on? Imagine two parts disagreeing while each passes
its checks. Which facts may vary independently? Where one choice determines
another, make the operation derive the consequence. Where both choices
belong to callers, preserve them and establish their required relationship
where they meet.

For a fixed batch with exactly one worker per job, choose a worker for each
job and derive the rosters by grouping those choices. If jobs may await
assignment, represent that case. If workers choose the order of their jobs,
membership alone cannot recover that order.

Follow the result through the next permitted call and through failure.
Distinguish what composition guarantees, what input checks establish and
what must still be true at the point of use. Test the contract against the
purpose and the implementation against the contract. Keep a local fix when
it covers every permitted path. Apply this directly within the requested
scope, without reciting the passage or adding a separate report.
