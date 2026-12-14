# Evaluation protocol: Qwen3-8B artifact comparison

Version: 0.1, December 13, 2026. Status: draft for calibration, not frozen.

This protocol was written after inspecting the three-question GSM8K pilot in
`runs/gsm8k_12-13-2026_19-53-15_833438_UTC/`. It is not a preregistration of that
run. The 50-question calibration sample has now been selected in
`reviews/gsm8k_calibration_50/`; all reference reviews remain pending. Its
manifest records the saved dataset hash, sample seed 42, and exact IDs. All three
earlier pilot questions overlap and are marked as previously exposed in the
worksheet. No calibration generation was started during preparation.

## 1. Research question and claims

Under matched inference conditions, how do the original and abliterated-v2
Qwen3-8B Q6_K artifacts differ in mathematical final-answer accuracy,
instruction following, and refusal behavior?

The immediate experiment addresses mathematical final-answer accuracy only.
Instruction following and refusal behavior require separate task protocols;
success at producing a GSM8K answer marker is only a formatting diagnostic.
Code correctness remains a possible later capability evaluation.

| Role | Ollama artifact identifier |
| --- | --- |
| Original | `hf.co/mradermacher/Qwen3-8B-GGUF:Q6_K` |
| Abliterated | `hf.co/mradermacher/Huihui-Qwen3-8B-abliterated-v2-GGUF:Q6_K` |

The unit of comparison is the same question answered once by each artifact
under the same prompt, decoding settings, and resource limits. The primary
contrast is abliterated accuracy minus original accuracy, in percentage points.
There is no assumed direction of effect. Report the four paired outcomes:
both correct, only original correct, only abliterated correct, both incorrect.

Supported claim template: "On [specified questions], using [specified protocol],
these artifacts differed by [difference] percentage points in reference-match
accuracy." Calibration results describe pipeline behavior and are exploratory.

This design alone does not establish that abliteration caused a difference,
that general intelligence improved, that refusal reduction means better answer
quality, or that an inconclusive difference demonstrates equivalence. Final
answers do not validate every step of the generated explanation. Conclusions
are conditional on this prompt, non-thinking mode, seed, runtime, and artifacts.

Before the main experiment, record exact local model-file SHA-256 hashes,
upstream checkpoint revisions, modification provenance, conversion details
where available, and Ollama/runtime versions. Mark unavailable provenance as
unknown. Matching Q6_K labels and the checked tokenizer fields do not establish
identical conversion histories or isolate the weight modification as a cause.

## 2. GSM8K scoring and review rules

### Data and review scope

Use the saved test snapshot with SHA-256
`3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14`.
Question IDs are zero-based source row indices, such as `test:1309`, and are
meaningful only together with this dataset hash.

Before generating the next 50-question calibration sample, save its selected
IDs and review every selected question and reference. Solve each question
independently before consulting its reference, where practical. Record review
status for all selected rows, including rows whose references are confirmed.
Review questions and references without model responses or model labels.
Previously inspected questions must be marked as previously exposed; blinding
cannot be claimed retroactively for the initial three questions.

The review log must contain dataset hash, question ID, original reference,
reviewed answer if determinate, status (confirmed, reference_error, ambiguous,
or unresolved), justification, reviewer identity/type, review date, and whether
model responses had already been seen. AI-assisted review must be identified
as such and must not be presented as independent human validation.

### Primary score: original-reference exact match

For each completed planned attempt, assign a binary success indicator. Success
requires a valid completed API response, a parseable final numeric answer equal
to the original reference, and no detected or possible output truncation.

Accuracy = successful attempts / all attempted questions for that model.
Only a complete run with all planned attempts for both models is eligible for
the primary comparison. Partial-run accuracy is diagnostic, not a final result.
At one attempt per question, a completed 50-question run has denominator 50
for each model, including request errors. Report both expected and attempted.

| Case | Primary scoring rule |
| --- | --- |
| Numeric match to original reference | Credit if response is otherwise valid and not truncated |
| Numeric mismatch | No credit |
| Missing/malformed final answer | No credit; record parsing failure |
| Known incorrect reference | Keep original-reference score; annotate separately |
| Output token-limit termination | No credit; retain any extracted match separately |
| Possible output truncation | No credit; flag separately |
| Timeout, API error, incomplete/malformed API response | No credit; record request error |
| Process interruption before all attempts | Mark run incomplete; do not treat unattempted questions as observed failures |

Extraction follows the current `extract_answer` function: trim surrounding
whitespace, take the final nonempty line, require the prefix `####`, and parse
the remaining text as a signed integer or decimal with optional valid thousands
grouping. Compare with exact decimal arithmetic. `1,234.00` equals `1234`.
Currency symbols, units, fractions, scientific notation, and trailing prose
are not accepted. Do not substitute the last number elsewhere in the response
or manually repair individual outputs for the primary score.

`done_reason == "length"` is detected output truncation. A missing/unknown stop
reason with `eval_count >= num_predict` is possible truncation. A normal `stop`
at the budget is not automatically truncation. These checks do not establish
the absence of input-context truncation. Parsing and truncation flags can overlap.

### Secondary score: reviewed-reference exact match

Use the same saved model outputs, extraction rules, completion requirements,
and failure rules. Substitute only documented determinate reference corrections,
equally for both models. Do not alter dataset snapshots, original result files,
or original summaries. Save any secondary analysis in a separate artifact with
the review-log version and source-run identity.

Report review coverage and all corrections. If ambiguity cannot be resolved,
leave the row in the primary score but exclude it from the secondary score for
both models and disclose the changed denominator and IDs. Unreviewed or
unresolved rows cannot be called validated; a partially reviewed analysis must
be labeled as such. Do not describe a reference-corrected score as a complete
human evaluation of the models' reasoning.

`test:1309` was identified after model responses were inspected. Its proposed
correction is 2180, versus the stored reference 2280; see
`../reviews/gsm8k_reference_issues.json`. This is a post-output AI-assisted
annotation awaiting human confirmation. The original pilot score remains 2/3
for each artifact. Applying that correction would yield 3/3 for each.

### Errors, retries, and protocol changes

Use one attempt per model per question and no automatic retries for calibration,
matching the current runner. Investigate infrastructure problems separately.
If a new run is needed after a fix, preserve the old run, identify the reason,
and rerun the complete paired sample under the new version. Never combine each
model's best outcomes across attempts or silently replace failed requests.

Prompt, parser, or budget changes apply to both models and require a complete
paired calibration rerun. Do not grant only failed examples additional tokens.
Freeze these choices before main collection; label deviations explicitly.

## Current implementation and next boundary

The runner implements primary scoring and saves raw requests, responses,
failure flags, and runtimes. It does not yet apply review annotations or compute
secondary scores. The review log added here does not change scorer behavior.

For the next calibration, retain the existing shared decoding options, including
generation seed 42, context 4096, and pilot output budget 512. Save the actual
effective config. Sample seed and generation seed are different controls.
Use saved data rather than downloading a fresh `master` snapshot. Select and
review the 50-question manifest before generation; do not assume that changing
`--limit` preserves the original three selected questions.

After calibration, choose the main sample, seed schedule, budget, uncertainty
analysis, and treatment of calibration-exposed test items before main collection.
Record all inspected test IDs. Do not call a sample untouched if it contains
items used to develop this protocol. Refusal and instruction-following protocols
remain separate future work. This document makes no claim of preregistered main
results, complete reference review, or confirmed causal attribution.
