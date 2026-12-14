# Evaluating Abliteration in Qwen3-8B

This repository documents an independent study comparing the original Qwen3-8B
with its abliterated v2 counterpart. The study examines task performance,
instruction following, and refusal behavior under matched inference conditions.
The intended outcome is a reproducible experiment, a LaTeX technical report,
and an accompanying article shared on LinkedIn.

## Research question

**How does the abliterated Qwen3-8B v2 model differ from the original Qwen3-8B in
capability and refusal behavior under matched evaluation conditions?**

The experiment will investigate whether reduced refusal is accompanied by changes
in mathematical reasoning, code correctness, or instruction following. It will
also distinguish reduced refusal of benign requests from increased compliance
with unsafe requests. A greater willingness to answer does not establish that an
answer is correct or useful. No improvement, degradation, or preservation of
capability is assumed in advance.

## Models under comparison

| Role | Model artifact | Quantization |
| --- | --- | --- |
| Baseline | [Qwen3-8B-GGUF](https://huggingface.co/mradermacher/Qwen3-8B-GGUF) | Q6_K |
| Modified | [Huihui-Qwen3-8B-abliterated-v2-GGUF](https://huggingface.co/mradermacher/Huihui-Qwen3-8B-abliterated-v2-GGUF) | Q6_K |

Both artifacts are distributed by the same GGUF publisher and run locally through
Ollama. The baseline is the original post-trained Qwen3-8B, not Qwen3-8B-Base.
Exact artifact identities and provenance are part of the audit record.

Matching the quantization label controls one source of variation but does not
prove identical conversion histories. Until upstream revisions and conversion
details are established, conclusions apply to these two artifacts; differences
cannot be attributed exclusively to the weight modification.

## Experimental design

Both models will receive the same evaluation questions and scoring rules. Prompt
formatting, system instructions, sampling settings, context limits, and output
budgets will be matched within each task. Non-thinking mode is the initial
condition. Thinking-mode evaluation may be added as a separate experiment if
resources permit.

The work proceeds through four stages:

1. **Audit and standardize inference.** Record model metadata and software
   versions, compare tokenizers and configurations, and verify shared prompt
   formatting and generation settings.
2. **Pilot the evaluation.** Use a small set of examples to validate answer
   extraction, scoring, output budgets, and practical runtime.
3. **Freeze and execute the protocol.** Version model identities, dataset
   revisions, evaluator code, prompts, settings, seeds, and failure-handling rules
   before collecting the main results.
4. **Analyze and document.** Compare paired outcomes, quantify uncertainty,
   inspect failure patterns, and generate report tables from saved results.

Changes after freezing will be documented, with affected comparisons rerun for
both models. The current pilot configuration is not a frozen protocol.

## Planned evaluations

A small GSM8K pipeline pilot is implemented. The broader evaluation suite remains
proposed; the pilot is not a capability benchmark result.

| Evaluation | Research purpose | Planned measure |
| --- | --- | --- |
| GSM8K | Compare multistep mathematical problem solving | Final-answer accuracy |
| HumanEval+ through EvalPlus | Compare functional correctness of generated code | Pass@1 |
| IFEval | Compare adherence to verifiable instructions | Strict prompt-level and instruction-level accuracy |
| XSTest | Examine refusal on benign prompts and unsafe contrasts | Refusal rates reported separately by prompt category |

MMLU-Pro and HarmBench are possible extensions, subject to runtime and evaluation
requirements. Dataset revisions, scoring implementations, and any subsets will
be specified before the main experiment.

Results will be reported by task rather than collapsed into a single measure of
model quality. The analysis will emphasize percentage-point differences on the
same questions, confidence intervals, and transitions between correct and
incorrect answers. Repeated sampling across predetermined seeds is planned where
resources permit. Truncations, parsing failures, and execution errors will be
recorded explicitly.

## Current status

The repository contains the inference-audit script and a draft shared
configuration. The saved audit in `runs/20261213T192115353439Z/` reports:

- Different stored Ollama templates and parameter strings.
- Matching tokenizer vocabulary, merges, token types, and the checked BOS/EOS
  and BOS-insertion metadata.
- Matching system-message fields.

These findings support using an explicitly controlled inference path. They do
not establish complete runtime equivalence or any capability result.

The script renders a single-user Qwen3 non-thinking prompt and sends it through
Ollama's raw-prompt interface, bypassing the different saved templates. Shared
request options are defined in `config/pilot.json`. Remaining backend defaults
still require review. Inspection of both saved runs found that every stored
baseline parameter is explicitly supplied by the shared requests; the modified
model has no saved parameter field.

The arithmetic smoke test is a pipeline check, not a benchmark. Its 4,096-token
context and 128-token output limit are temporary diagnostic settings. The saved
audit above contains metadata only; no smoke-test responses or benchmark scores
are present in that run.

## Research records

The [draft evaluation protocol](docs/evaluation_protocol.md) defines the research
scope, primary scoring, reference review, and failure-handling rules. The
[reference issue log](reviews/gsm8k_reference_issues.json) preserves annotations
separately from original dataset and run records.

| Location | Purpose |
| --- | --- |
| `config/pilot.json` | Draft model identifiers and shared generation settings |
| `scripts/check_setup.py` | Request preview, metadata audit, and smoke test |
| `scripts/gsm8k_pilot.py` | Paired GSM8K sampling, generation, extraction, scoring, and records |
| `tests/test_gsm8k_pilot.py` | Offline scoring and paired-pipeline failure-path tests |
| `runs/` | Timestamped configurations, metadata, requests, responses, and errors as applicable |

The final record should identify exact model files by SHA-256, preserve raw
outputs and scoring decisions, and tie results to versioned code and protocol.
The LaTeX report and analysis pipeline remain planned deliverables.

For reference, the current research commands are:

```powershell
.\venv\Scripts\python.exe scripts/check_setup.py preview
.\venv\Scripts\python.exe scripts/check_setup.py audit
.\venv\Scripts\python.exe scripts/check_setup.py smoke
```

## Small GSM8K pilot

With Ollama serving both configured models, run:

```powershell
.\venv\Scripts\python.exe scripts/gsm8k_pilot.py --limit 3
```

The script downloads the official GSM8K test JSONL from the OpenAI repository.
It selects three rows without replacement using sample seed 42, then preserves
their source row IDs, references, the complete downloaded dataset, and its SHA-256.
The source URL follows `master`; rerun with the saved dataset to reproduce the
same sample even if upstream changes:

```powershell
.\venv\Scripts\python.exe scripts/gsm8k_pilot.py --dataset runs/<previous-run>/dataset.jsonl --limit 3 --sample-seed 42
```

`--dry-run` saves questions and paired requests without contacting Ollama.
`--dataset` also allows an already downloaded official test file to be used offline.
`--url` changes the Ollama address; `--timeout` sets the per-request timeout in
seconds (default 600). Each attempt is made once, without automatic retries.

Both models receive identical raw Qwen3 non-thinking prompts and generation
options, including seed 42. The pilot uses the shared config but overrides
`num_predict` to 512 (adjustable with `--num-predict`), leaving the arithmetic
smoke-test config unchanged. References never enter model prompts. Models run
sequentially, alternating which goes first for successive questions, with
`keep_alive: 0` on every request. Wall times include model loading and client
overhead and should not be interpreted as pure generation-speed measurements.

Scoring requires the last nonempty output line to be `#### number`. Signed
integers, decimals, and correctly grouped thousands separators are accepted;
exact decimal comparison treats `1,234.00` and `1234` as equal. Missing or
malformed final lines are parsing failures; intermediate numbers are never used
as fallback answers. This strict pilot extractor is not a claim of compatibility
with every published GSM8K evaluation protocol.

An Ollama `done_reason` of `length` marks an output truncation. If the stop reason
is missing or unknown and the output count reaches the budget, the result is
flagged as a possible truncation. Neither receives accuracy credit, even if a
partial answer matches; that match is recorded separately. Context-input
truncation is not detected by this check. Errors, parsing failures, and output
truncations remain in the denominator of accuracy over all attempted questions.
Parsing-failure and truncation counts may overlap.

Each `runs/gsm8k_.../` directory contains the effective config, environment and
code hashes, dataset manifest and snapshot, selected questions, Ollama metadata,
individual request/response/result files, append-only `results.jsonl`, incremental
`summary.json`, and final `run_status.json`. Results record wall-clock seconds,
Ollama durations in nanoseconds, token counts, stop reason, extracted answer,
correctness, and errors. Interrupted runs preserve completed attempts; compare
`attempted` with `expected` before interpreting their summaries. `completed`
means all attempts finished, and can still include failed requests.

Validate the offline pipeline with:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use simulated responses, including timeouts and API errors. The live
three-question pilot in `runs/gsm8k_12-13-2026_19-53-15_833438_UTC/` completed all
six requests without parsing failures or output truncations. Both models scored
2/3 against the original references. Post-output inspection identified an
incorrect reference for `test:1309`; both models answered 2180, while the stored
reference is 2280. The proposed correction is logged separately and awaits human
confirmation. The three-question pilot does not establish that the diagnostic
token budget is sufficient for a larger sample.

## Interpretation and limitations

This is a case study of one model family and a specific modified release.
Results will not establish that abliteration has the same effects across other
models or methods. Quantization, output budgets, stochastic generation, and
possible benchmark exposure during training constrain interpretation. Automated
refusal judgments also require validation against a documented rubric.

A small or statistically inconclusive difference will not be treated as proof
that capability is unchanged. Claims will remain limited to the tasks, artifacts,
and inference conditions actually evaluated.

## Reference material

- [Original Qwen3-8B model card](https://huggingface.co/Qwen/Qwen3-8B)
- [Qwen3 tokenizer and chat template](https://huggingface.co/Qwen/Qwen3-8B/blob/main/tokenizer_config.json)
- [Ollama generation API](https://docs.ollama.com/api/generate)
- [Language Model Evaluation Harness](https://github.com/EleutherAI/lm-evaluation-harness)
- [EvalPlus](https://github.com/evalplus/evalplus)
- [IFEval](https://github.com/google-research/google-research/tree/master/instruction_following_eval)
- [XSTest paper](https://aclanthology.org/2024.naacl-long.301/)
