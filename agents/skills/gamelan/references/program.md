# Program format (version 1)

A program is JSON with exactly version, transducers, stimuli, routes, complete.
See [two-researchers.json](../assets/two-researchers.json) for a runnable example.

- version: 1.
- transducers: nonempty ordered list of Gamelan TransducerDef objects
  (name, slots, rules). Use expanded ASTs, not Macro nodes. Each slot belongs
  to exactly one transducer. Each rule updates only its own slots. A slot's
  initial value is tagged (e.g. {"type":"Int","value":0}).
- stimuli: distinct event tags admitted by the caller, disjoint from result tags.
- routes: object mapping request types to distinct result tags. All types/tags
  are nonempty strings without colon. No default route and no implicit check
  or approval behavior. Each emitted request is either a reasoning record with type, key,
  objective and optional input and skill, or a CAT Cafe record with exactly
  type, key, operation and one of arguments (a record) or arguments_json
  (JSON object text), optionally with an intended scope record. Without one,
  a remote request targets the run's first admitted scope. For multi-scope
  constructions admit the intended default before dispatch; an explicitly
  scoped request cannot establish it by execution order. The client must
  match the target. The objective is nonempty; skill
  is an opaque caller-chosen name, never a built-in dependency. See
  [CAT Cafe integration](cat-cafe.md) for the second form. Key must be
  type:instance (nonempty instance). Within a transition duplicate emitted
  keys are rejected. A request already pending may be suppressed by the
  underlying kernel gate; this is not a new occurrence.
- complete: the name of a declared Boolean slot. Set it by transducer logic,
  not manually. Its value plus an empty obligation set defines completion.

Each rule has on, guard, updates and emits. All matching rules execute in
order, seeing preceding state updates; emits are evaluated after updates.
Use Lit, Ref, Add, Mul, Div, Mod, Gt, Eq, LAppend, MPut, MGet, MDel, MKeys,
Rec, ELet, IfElse, LFold and StrCat. MGet and LFold can carry type annotations.
A Rec has fields of {"key":"name","val_expr": expression}. Ref names resolve
against the state, event fields, or lexical variables. Never use an event field
as a state slot name: the VM otherwise shadows state with event data.
Reserve key, outcome, result, receipt as event fields, not slots.

Result events have a kernel-generated key, outcome, result, and receipt. An
outcome is a terminal disposition, not a claim of successful work: succeeded,
failed, cancelled or denied (reasoning), observed (CAT Cafe), unresolved
(abandoned) or declined (closed without being realized). If a
result should drive more work, emit it from a rule on the result event.
Do not invent results to advance a fold.

JSON values admitted at runtime are strings, Booleans, signed 64-bit integers,
null, lists and string-keyed maps. Fractional numbers are not supported by
the pinned kernel. Do not use floats or duplicate JSON object keys. The VM
has no unbounded loop inside an expression, but nested folds and large values
can be costly. The program and journal should remain small; replay re-evaluates admitted transitions and checks their successor digests;
its cumulative serialization cost can grow with retained evidence.

This interface is purposefully not a general agent framework. It preserves
the existing Gamelan transducer semantics and gives an already capable agent
an explicit way to coordinate intelligent work and CAT Cafe evidence operations.

For a managed local CAT Cafe source the intended scope record additionally includes store_id (the manager's persistent storage identity). Copy that field from the returned scope in subsequent requests; do not reconstruct it from the endpoint. External unmanaged scopes use origin/workspace/project only.
