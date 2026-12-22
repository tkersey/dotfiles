# Tracing work and comparing alternatives

Start with a change someone actually had to make. Follow a request or command
from the caller to its effects and back. Look for the first decision that
forces several people or programs to agree. Trace one representative change
through the proposed design too. A diagram of the current components can
hide an alternative that removes the need for several of them at once.

Use the repository's own search, build graph, compiler, registration paths,
deployment definitions, tests and traces as applicable. Check how generated
files are made and who consumes them. An empty search can miss a runtime
registration, a language, an external client or an older deployment. Say
what a source establishes and where its coverage ends.

## What would change the choice?

| Recurring work | Construction worth trying | Evidence that could rule it out |
|---|---|---|
| Updating a factory, configuration and registrations together | Pass a dependency directly or supply just the operation the consumer needs | The caller gains a forbidden operation, loses lifecycle management or must still support dynamic registration |
| Rebuilding a large client for a few calls | Generate only the used surface or replace it with a narrow client | The handwritten path duplicates schema evolution, compatibility checks or error handling |
| Maintaining a gateway that forwards a call | Call the owner directly or derive a thin compatibility endpoint | An external consumer relies on schema, policy, ordering or cache behavior |
| Shipping a web stack for static content | Use native navigation, forms and a small handler for the interactive path | Back navigation, accessible errors, validation or the checkout sequence stops working |
| Keeping several flags and database rows in sync | Represent valid alternatives directly or make the update one transaction | An existing reader loses a supported state, a retry repeats an effect or cancellation can no longer finish |
| Maintaining custom build or deployment steps | Use an existing runner or remove duplicated configuration | Compare actual build inputs, test selection, release artifacts, rollout policy and rollback |
| Repeatedly reconciling reports from several writers | Make publication conditional on the snapshot used for the decision | A writer can use a stale judgment, lose a distinct report or bypass the condition |

These are alternatives to investigate. A framework can already be the
cheapest way to meet a requirement.

## Worked example · Two reports arrive together

Two reviewers can describe the same observation differently. A client lock
covers reading the log, judging whether a report is new and appending. A
smaller client becomes possible if the store can atomically reject an append
when the judged snapshot has changed, including on the first write.

Try both reviewers reading an absent log. Let one publish, then lose its
reply. After recovery the second attempt must respect the first publication.
On conflict, read the new state and judge the report again. Attaching a new
revision to an old decision can create a duplicate. Dropping the second report
unconditionally can lose an independent observation. Try both inputs.

The store can own the ordering guarantee while reviewers still own the
meaning of “same observation.” Test every supported writer, including imports.
Keep the existing coordination until the replacement covers the required
paths. If a reply is uncertain, reconcile the effect with its owner before
another attempt.

## Account for the whole change

Compare the same use and the same change on each candidate. Which facts must
be authored independently? Which can be derived? Count required edits, lookups,
tool invocations, hidden lifecycle steps, deployment dependencies and time
to equivalent verification when those costs matter. Separate observed counts
from estimates, one-time transition costs from recurring costs, and local
savings from work another owner inherits.

For a protocol, compare allowed and forbidden steps, outcomes, effects and
remaining choices at the affected states. A transition table can help.
Compare against the accepted contract, including old data and permitted
clients. Use isolated replay when running both paths would repeat a real
effect. Establish how outstanding work finishes or rolls back before
retiring its owner. A reversible code change can still leave irreversible data.
