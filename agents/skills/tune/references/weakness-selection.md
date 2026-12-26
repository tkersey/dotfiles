# Weakness-first intervention selection

Load within [authoring.md](../authoring.md) when candidate skill changes differ
in semantic scope, a short edit risks imposing an overbroad ban, or a
regression guard risks overfitting one episode.

```text
semantic weakness != physical smallness
```

A one-line `always` or `never` ban can prohibit many lawful future behaviors,
while a coherent multi-file alignment can be semantically weaker when it
expresses one narrowly conditioned rule consistently across `SKILL.md`, its
contract, and metadata. *(Adapts Bennett's insight that the optimal hypothesis
is the weakest valid one, not the shortest, without assuming formal task
distributions.)*

## 1. Validity before weakness

A candidate enters comparison only if it:
1. produces the expected delta on current evidence;
2. preserves protected contracts and valid near misses;
3. stays inside the authorized package surface;
4. introduces no contradiction, prohibited route, or unowned authority;
5. leaves its claimed effect observable.

An invalid candidate is never rescued by being short, weak, or cheap.

## 2. Conservative dominance

Let $E(c)$ be the future episodes still permitted by valid candidate $c$ under
protected contracts. Candidate $a$ is provably weaker than $b$ when
$E(b) \subsetneq E(a)$ (everything $b$ permits remains permitted by $a$, while
$a$ avoids at least one unnecessary restriction).

Reject strictly stronger valid candidates unless evidence supplies a concrete
domain prior against the extra behavior $a$ preserves. When neither extension
contains the other, preserve genuine incomparability—never invent numeric
weakness scores or break semantic incomparability by diff size alone.

## 3. Practical probes

- Is the rule bound to the exact witnessed trigger, route, phase, or owner?
- Which lawful future behaviors outside the witnessed class does it forbid?
- Could a causal condition at the owning decision replace a downstream ban?
- Could an outcome relation replace exact wording, order, or artifact shape?
- Does a short sentence smuggle in `always`, `never`, or unconditional
  activation?
- Can the target's existing vocabulary express the needed distinction? (If not,
  report a representation gap rather than claiming global weakness.)

Examples:
- **Missed activation:** Prefer *"activate when closeout cues and required
  decision surface are both present; preserve non-triggers"* over *"always
  activate on every review."*
- **Ceremonial activation:** Prefer *"stop with no action when no route, proof,
  or state changes"* over *"disable implicit invocation globally."*

## 4. Minimize physical realization last

Only after semantic selection (or to break a genuine semantic tie), prefer:
`no edit` → `delete or consolidate` → `clarify existing rule` → `repair
artifact/operation` → `add one conditional reference` → `add substantive
operation` → `update contract`. A longer realization is right when it expresses
the weaker valid rule faithfully.
