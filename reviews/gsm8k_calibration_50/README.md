# GSM8K 50-question calibration preparation

Selection is complete; reference review is pending. No generation was started.

- `manifest.json`: source hash, sampling method, exact selected IDs, and earlier exposure.
- `questions.json`: the selected questions and unchanged supplied references.
- `reference_review.md`: editable worksheet; solve each question before opening its reference.
- `planned_config.json`: planned models and options, with output budget 512. This is a preparation snapshot, not evidence of executed settings.

Complete all worksheet entries before generation. Preserve original references and
record corrections separately. Pending or unresolved items require explicit handling
under `docs/evaluation_protocol.md`; do not silently drop them from primary scoring.

The current runner does not accept this manifest as input and does not read the
planned config automatically. Before a later run, verify the dataset hash, regenerate
the selection with limit 50/sample seed 42 and compare IDs with this manifest, and
check the effective model identifiers/options against the planned config. Passing
`--dataset` is necessary to avoid fetching a different upstream snapshot. Changing
selection logic or settings requires documenting a new preparation version.

All selected IDs become calibration-exposed when reviewed. Record any additional
inspected test items as well. Do not claim the later main evaluation is untouched
if it includes calibration-exposed items.
