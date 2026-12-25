# History and observational classes

## Current applicability

Re-evaluate each historical witness against the accepted Goal and current head.
Retain its original admission, subject and sources even if it was mistaken.
Only `still-present` and `transformed-applicable` establish current pressure.
For a transformation show how the original preconditions, operation and
consequence map to the new subject. `already-excluded` is historical.
`not-comparable` and `unknown` cannot prove current recurrence or falsification.

Reuse a decision while its premises hold. A new guard may change reachability
without changing the original fact. Changed authority may change entitlement
without changing either execution. Recheck affected judgments, including any
shared premise, against the full relevant basis. Preserve required fresh checks.

## Evidence horizon

Compare exact prior owner evidence and the relevant projected corpus (using a
full-store projection only when proving `first-observed` or exhaustive absence).
Follow linked IDs and compare obligations, boundaries, traces and consequences
across law names and repository labels. A shared label can conceal changed
authority. State what recurs and which prior subject establishes it.

Compare who or what is bound, the required behavior, preconditions and allowed
exceptions. Requiring a checker to enforce a rule is a distinct obligation
from requiring production to obey it. Two production entry points may be
covered by one law even when an exclusion covers only one. Use the issuance
to distinguish family scope from horizon conditions such as version or time.
If the source cannot settle that distinction, retain the uncertainty.

- Separate another report of the same occurrence from independent evidence.
- Distinguish a surviving violation from a return after demonstrated exclusion.
  Two positive observations alone establish neither uninterrupted survival nor
  an intervening fix. Record what is known about the interval.
- A newly observed sibling may establish recurrence of a supported mechanism
  without establishing that this particular trace occurred before. A disjoint
  mechanism or a newly adopted obligation does not establish that recurrence.

Decide the status at a stated scope in this order. `current` and `prior` are
true for a demonstrated instance now and earlier at that scope. `prior` is
false when the compared history shows none. `coverage` is `complete` only when
that comparison included all history relevant to the scope. History outside
the scope is no input. Its gaps can neither undo positive evidence nor block
a first occurrence. Leave undecided premises unknown.

```js
function recurrence({current, prior, coverage}) {
  if (current !== true) return 'unknown';
  if (prior === true) return 'recurring';
  if (prior === false && coverage === 'complete') return 'first-observed';
  return 'unknown';
}
```

Absence in an incomplete history proves neither disjointness nor family
completeness.

## Observational classes

Keep three questions separate.

1. **Same witness?** Combine duplicate reports of the same law, original
   subject, trace and consequence. Keep all provenance. Name the material
   difference for independence, such as input partition, transition, entry
   point, producer, consumer, incident or schedule. Copied tests, more reviewers
   and several symptoms of one execution add no independent runs. One run can
   still decide several distinct obligations. Preserve the shared origin.
2. **Same observation?** Group only independently judged members with the
   same law and authority, boundary, compatible applicability and discrepancy.
   Justify the comparison across the whole group, including any claimed shared
   cause. Keep incompatible evidence separate. A singleton suffices when
   grouping is uncertain. Distributed owners can share a class.
3. **Same cause?** Attach hypotheses to the witnesses they explain. They can
   overlap or span classes. If A and B share a parser and B and C share a cache,
   neither explanation covers all three without further evidence. Preserve both
   links. Distinguish observed members from predicted siblings and state what
   would discriminate competing explanations.

Name a class by the shared law, authority, boundary and observable difference.
Keep its ID local to the fold. A revised explanation alone cannot rename the
observation. Reordering, splitting batches or adding a duplicate report must
preserve the judgments and their consequences for the same combined evidence.

## Post-elimination relation

Compare each accepted, current, entailed violation to the exact issued claim.
Preserve its issuance, law, domain and validity horizon. Check what the claim
actually excludes. For example, a failure on a new entry point can contradict
an explicit assertion of exhaustive coverage while leaving a narrower assertion
about one entry point intact.

Use the following decision in order. `contradicts` requires evidence that the
observation and the issued assertion cannot both hold, either by family
membership under the exclusion or by a stated falsifier that entails this
contradiction. A cue to investigate can reopen the explanation without
contradicting the assertion. Record that cue separately. Leave undecided
premises unknown. No execution of this reference is required.

```js
function relation({claim, accepted, current, entailed, law, horizon, contradicts, disjoint}) {
  if (!claim) return 'none';
  if (accepted !== true || current !== true || entailed !== true) return 'unknown';
  if (law === 'different') return 'different-law';
  if (law !== 'same') return 'unknown';
  if (horizon === 'outside') return 'outside-horizon';
  if (horizon !== 'inside') return 'unknown';
  if (contradicts === true) return 'same-claim';
  if (contradicts === false && disjoint === true) return 'same-law-different-family';
  return 'unknown';
}
```

Retain the reason for ineligibility or uncertainty. A new requirement reopens
Goal authority without retroactive force. Only a supported `same-claim`
falsifier warrants revocation on this basis. The authorized caller decides
that consequence. A wider accepted Goal may still require action.
