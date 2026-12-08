# Gamelan integration

CAT Cafe is a domain skill, not a coordinator. Use the Gamelan skill for transducer construction, simulation, durable claims and journals, fan-out/fan-in, branching and replay. Emit CAT Cafe requests from a transducer and execute them with that skill's `cat-cafe` command, as described in its CAT Cafe reference. It binds the client from the explicitly selected environment (a program cannot choose the URL, workspace or project), plans and authorizes each operation before claiming it, journals every observation, and never retries. Use its documentation and pinned version as the authority on program syntax.

A useful calibration construction:

1. Bind an independently adjudicated population and candidate revision.
2. Emit read/test requests only for the relevant targets; correlate each result to its case.
3. Retain pending job IDs, failures, missing evidence and spend; let the coordinator resume or reconcile without blindly resubmitting.
4. Feed paired, adjudicated binary outcomes into `calibrate.binary`. Never convert failed or absent measurements into negative candidate judgments; record them as inconclusive.
5. Use reasoning effects to investigate disagreements, propose a candidate revision, and run a new campaign on retained and held-out cases.
6. Publish only the approved revision and monitoring policy through authorized effects.

Replay of recorded results is not reexecution or an independent measurement. An effect already dispatched may survive caller cancellation; reconcile the external state before reissuing it. Gamelan owns coordination; CAT Cafe retains its existing domain-side workers and records. Neither skill implements another scheduler.
