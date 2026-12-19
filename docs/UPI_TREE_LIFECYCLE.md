# UPI — the tree cycle and the mirror

**Document status:** Proposed introduction  
**Principle:** Seed → Mirror → Bearing V → New growth  
**Purpose:** Make UPI understandable for a person or an AI without an oral history of the project.

This page explains the cycle. It does not replace `docs/STATUS_MODEL.md`, the schemas, the running code, or the human approval boundary. Record status still means what the status model says. `verification_type` for a software check is `software_test`. This page does not assign `EST` and it does not write canonical `data/`.

The tree is a teaching picture. Biological processes and UPI's program functions are not the same thing. In project vocabulary the picture is `SYM`.

## 1. Start with a seed

An investigation starts with something:

- a question
- an observation
- a mathematical relation
- a practical experience
- a philosophical or religious interpretation
- a pattern that is not yet explained

UPI does not require the seed to be proved already.

**The origin of a question does not decide whether it may be examined.**

That does not make every explanation scientifically equal. The inquiry is open. The status of a conclusion is decided by the test.

## 2. The tree as a readable model

A tree is a picture of a structure that can grow, branch, adapt, and carry its continuity forward.

<p align="center">
  <img src="ui/upi-tree-lifecycle.svg" alt="Teaching picture of the UPI tree: crown, mirror, trunk, roots, and the well of open inquiry" width="340">
</p>

| Tree | UPI |
| --- | --- |
| Seed | The original question or hypothesis |
| Water and nourishment | Information flow and new observations |
| Roots | Evidence, provenance, and history |
| Trunk | Bearing verified relations |
| Branches | Derivations, models, and hypotheses |
| Crown | New areas and new questions |
| Damaged branch | An identified fault |
| Regrowth | Correction and restoration |

## 3. The basic cycle

**Question → Information → Testing → Bearing structure → Feedback → Next question**

<p align="center">
  <img src="../assets/upi-tree-lifecycle.png" alt="Six steps around V. The mirror sits between testing and the bearing structure." width="720">
</p>

The figure shows those six steps around **V: preserve and test**. The mirror is the passage from testing to a bearing relation. It is not a new record status.

### Step 1 — Seed: question

Record the idea without demanding a finished explanation.

### Step 2 — Inflow: information

Collect the relevant observations, sources, calculations, and alternative readings.

The flow stays open for a legitimate inquiry, with respect for applicable legal, privacy, and security limits.

### Step 3 — Testing: the mirror

Use Tripp, Trapp, Trull to examine whether the relation holds.

### Step 4 — Structure: bearing V

Only a conclusion with sufficient support may carry the next verified level.

### Step 5 — Feedback

Record what held, what failed, and what is still unknown.

### Step 6 — New questions

Let the result open new inquiries without losing knowledge that is still valid.

The cycle can repeat. A turn does not have to end in a final answer.

## 4. Mirror verification — Tripp, Trapp, Trull

The mirror stands between testing and the bearing structure. It does not change V. V remains: preserve what holds, and test what is proposed.

### Tripp (+): formulate

- What is claimed?
- Which assumptions does it require?
- What result is expected?
- How could the claim be tested?

### Trapp (−): try to break it

- Is there a counterexample?
- Are the dimensions correct?
- Is a necessary dependency missing?
- Do any observations contradict the claim?

### Trull (↔): compare and preserve

- Do the stated control paths support the conclusion?
- Are those paths actually independent?
- Which relations hold?
- Which ones must be tested again?
- Which results stay valid whatever this outcome is?

Two calculations that share the same assumptions can show internal consistency. They are not automatically two independent experiments. A second run of the same function is a self-check.

When the paths disagree, neither side is chosen automatically. When a path lacks an input it requires, the scientific status is `STOP` and `stop_reason` names that input. Do not guess, and do not fill the gap by reading the rest of the repository.

## 5. When a seed is ready to test

An idea is ready for a defined test when:

1. The claim is stated so a reader can understand it.
2. It is possible to say what would support it and what would contradict it.
3. Assumptions and necessary dependencies are visible.
4. A separate control path can review the result without using the first conclusion as the answer key.

If these conditions are not met, the idea may remain an open question.

It must not be treated as verified.

## 6. Three possible outcomes

### Carries

The relation passes the defined test.

- Record the evidence.
- Keep the support path.
- Allow further derivation inside the stated conditions.

### Open

The material is not enough for a conclusion.

- Record what is missing.
- Keep the question.
- Resume the test when new material exists.

### Fails

The relation is contradicted or lacks necessary support.

- Identify the failing part.
- Check its dependencies.
- Correct that construction, or retire it.
- Keep independent results that are still valid.

These three words are teaching names, not new scientific statuses. Use the adopted status model:

- A conclusion that follows from explicit assumptions is `DER`. It is not a new `EST`.
- A falsifiable claim that has not been verified is `HYP`.
- A missing input or an unresolved boundary is `STOP`, with the missing piece named.
- A contradicted, dimensionally inconsistent, or unsupported claim is `ERR`.
- A picture, a philosophical reading, or a non-physical mapping is `SYM`.

A personal interpretation may be examined and described with respect. An empirical claim needs testable evidence before it is treated as scientifically verified.

## 7. Local faults and PatchLedger

A local fault must not cause an unmotivated global reset.

PatchLedger records:

- a stable fault identity
- the affected relation or branch
- documented correction attempts
- test results
- the reason for another try, or for a stop
- the latest valid support path

The fault identity is the triple of test id, expected outcome, and the SHA-256 of the input. The same triple is the same fault. A different test, a different expected outcome, or a different input is a new fault.

An attempt counts only when a real code or rule change was made, the relevant test was run against that change, the outcome still shows the fault or a regression inside the tests registered for it, and the outcome is logged. Running the same test again without a new change does not count. A tool abort, before any verdict exists, is the repair-log outcome `INCONCLUSIVE`. It is not a record status. It does not increase the counter and it does not reset it. Tripp, Trapp, and Trull are the three moments of the mirror. They are not record statuses and they do not replace `DER`, `HYP`, `STOP`, `ERR`, or `SYM`.

The running counter in this checkout is `upi.patch_ledger.PatchLedger`. It uses this identity and it does not clear independent records. A checkout that does not contain that module keeps the same protocol in writing. The counter implements this proposed repair rule as software. It does not adopt this page in place of the status model, and it does not change `validate_bridge_json` or a workflow's `max_attempts`.

### The three-attempt rule

After three distinct, documented, failed patch attempts on the same fault, stop that local repair and review the structure.

**STOP_REBUILD** is a repair decision, not a scientific record status.

A rebuild starts from the latest sustainable V. Earlier history and independent verified results stay. Another attempt on the same identity does not add a fourth failure reason. Three failures mean that this repair strategy has reached its stop. They do not mean that the trunk is false.

A documented patch closes that fault cycle only when it meets the expected outcome and no registered relevant regression test fails. A failure in one of those tests is a failed attempt. The workflow decision to close the cycle is not given in that case. Closure is a workflow decision for that fault identity. It is not a scientific record status. It does not close another fault, it does not raise `HYP` to `EST`, and it does not write canonical `data/`.

## 8. No unnecessary new physics

First ask whether the problem can be handled with relations, statuses, and methods UPI already has.

A new function is not automatically a new law of nature.

A technical limit today is not automatically a physical impossibility later. A promise of a future machine does not change a number that is already known, and it does not amend a conservation law inside the assumptions where that law applies.

When the existing structure is sufficient, do not add a status, a rule, or code only to give the same thing a new name.

## 9. The same function in different languages

People and AIs may describe similar relations through everyday pictures, cycles in nature, equations, physical models, and philosophical or cultural terms.

UPI looks for the shared testable structure. Similar words or symbols do not prove physical identity.

**Different names may describe the same relation. The same name may describe different relations.**

The test decides.

## 10. The scientific and philosophical boundary

Keep these apart:

- verified physics, inside its stated domain and provenance
- mathematical derivations
- testable hypotheses
- incomplete or unknown explanations
- philosophical, religious, and spiritual interpretations

Models may propose `DER`, `HYP`, `STOP`, `SYM`, and `ERR`. They do not assign `EST`. They do not write canonical `data/`. Agreement between two models is not evidence. A software test establishes the tested software behavior only.

## 11. A workflow that explains itself

A new person or AI should be able to:

1. Understand what the cycle is for.
2. Find the rules that apply to the current task.
3. Formulate a relation and try to break it.
4. Name missing evidence.
5. Stop without inventing an answer.
6. Continue from verified knowledge that was kept.

UPI should supply the context a task needs, rather than require the whole repository to be read for every task.

## 12. Acceptance criteria

| ID | Criterion |
| --- | --- |
| TREE-01 | A new idea can be recorded without a finished answer key |
| TREE-02 | Testable claims have explicit assumptions |
| TREE-03 | The counter-check can identify a counterexample |
| TREE-04 | Dependencies between control paths are stated |
| TREE-05 | Insufficient evidence leads to a traceable open state |
| TREE-06 | A local fault does not reset independent valid results |
| TREE-07 | New evidence allows the test to be resumed |
| TREE-08 | PatchLedger keeps history at `STOP_REBUILD` |
| TREE-09 | There is no automatic `EST` promotion and no canonical write |
| TREE-10 | A new participant can explain and follow the cycle without an earlier conversation |

These criteria are specifications of software behavior. `tests/test_tree_lifecycle.py` implements them against `upi.patch_ledger`. A run of that file is `verification_type` `software_test`, and `claims_experimental_verification` is false. This page does not report that run as experimental verification and does not assign `EST`.

## 13. The principle V

**Here, V means: preserve and test.**

What holds may carry further development.

What fails is corrected, tested again, or retired.

What is unknown may stay open.

No new conclusion inherits verified status without a valid support path.

This introduction complements UPI's existing rules. It does not replace the status model, the schemas, the code, or the boundary where a human must approve.

---

**Seed → Mirror → Bearing V → New growth.**

Freedom to propose.  
A duty to test.  
The right to stop.  
The chance to grow again.

**Different seeds. The same open method of testing. New branches without pulling up the roots.**

*Different languages. The same pattern. Let the relation show the way.*
