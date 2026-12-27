# Find a problem worth solving

Start with the decision this conversation could change. Treat discovery as
both **forensic** (verifying what actually broke and why) and **proactive**
(bringing cross-account pattern recognition that helps the buyer see hidden
costs or risks).

## Prepare the call and handle early pushback

Enter every call with a short hypothesis-driven agenda and an upfront
agreement on the goal, available time and what a useful outcome looks like
(including agreeing it isn't a fit). Let each answer determine the next
question rather than marching through a checklist.

If the buyer asks for price or a direct answer early, give what is known
first—never dodge—then tie it to the deciding unknown: *“Deployments of this
shape typically run $40K–$75K depending on seat count and SSO/audit scope; to
narrow which end fits, can I ask two questions about how your team reviews
releases today?”* If they ask to jump straight into a demo, align on two
workflows they want to see succeed so the demo tests something real
([Demonstrations and proofs](demonstrations-and-proofs.md)).

## Reconstruct the cause—and verify the link to the outcome

Ask for the last concrete incident: what triggered it, where work waited, who
repaired it, what broke downstream and how an ordinary week compares with the
exception. A painful outage establishes possibility; check frequency before
sizing impact.

**Test the full causal chain before claiming our offer moves the target
outcome.** Replay the buyer's actual workflow with and without the change,
checking for bottlenecks, review cutoffs, parallel tracks and fixed dates:

- If a 6-week release waited because automated tests missed a weekly review
  cutoff, faster tests only advance launch when no other prerequisite misses
  that cutoff—or when downstream staging runs in parallel with review and
  finishes last. Extra slack before an unmovable launch date creates no
  earlier launch.
- Compare an ordinary case with a rejected or delayed one to separate
  runtime bottlenecks, missing audit evidence and reviewer capacity.

Follow a credible chain of causes, then check a competing explanation and the
cheapest observation that separates them. When roles disagree, gather each
account independently before circulating a common draft and give each side a
chance to correct your version. A shared effect can warrant investigation
even while root causes stay disputed.

## Reframe with verifiable commercial insight

Sellers see dozens of comparable environments; most buyers see only their
own. When the buyer frames a narrow symptom (such as asking for one commodity
feature) while missing a larger operational, scaling or compliance exposure,
share the external pattern as a **hypothesis to test**, clearly attributed to
comparable peers—never as a claim about their environment until they confirm
it. Good reframing connects an operator's daily friction to an executive
priority the buyer already cares about.

## Establish urgency, priority and payoff

Separate three levels of urgency so neither side confuses pain with a funded
project:

- **Compelling event:** an external, immovable consequence if nothing changes
  by a real date (regulatory audit, contract renewal/notice cutoff, EOL
  platform, board-committed launch).
- **Chronic pain:** recurring friction that hurts weekly yet loses to Q3
  priorities unless tied to a larger initiative or budget owner.
- **No urgency / seller timeline:** seller quarter-end creates zero customer
  urgency.

Test priority concretely:
- What is the customer already doing about it, what work would lose time or
  budget if this starts, and what happens if the decision slips one cycle?
- What does the current arrangement protect? Ask what they would keep if they
  redesigned the workflow tomorrow.
- Translate executive slogans into observables: for *“fewer surprises,”* find
  the last surprise, the decision that arrived too late and what earlier
  signal would actually have changed.
- Ask what the last comparable project had to prove to win funding; a blank
  internal proposal template reveals the real comparison criteria.

Give the buyer a short, revisable problem statement (who experiences what,
how often, business impact and what remains uncertain) without product names
long enough to test alternatives fairly. If the problem matters but our
offering cannot change it, say so and recommend the better route.
