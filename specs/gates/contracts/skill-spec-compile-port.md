# Contract — skill-spec-compile-port

Provider: universal-skills US-CONTENT-R009.1
Consumer: pipelines PIPE-GATES-R016.121
Provider: universal-skills US-CONTENT-R009.2
Consumer: pipelines PIPE-GATES-R016.121
Provider: universal-skills US-CONTENT-R009.3
Consumer: pipelines PIPE-GATES-R016.121
Provider: universal-skills US-CONTENT-R009.7
Consumer: pipelines PIPE-GATES-R016.121

The freshness check compares a skill folder with the byte-exact output the owner compiler writes, so the ported parser and prompt render must mirror the owner model key for key, including the optional `evals` list.

## Wire shape

The `connector-standard` member `skill-compile` reads each skill folder's `skill.spec.yml` and compares the folder with the compiled output: the `SKILL.md` body between the spec markers, the per-model overlays and `evals/prompts.jsonl`. The ported parser accepts exactly the owner key set — `goal`, `outputs`, `required_tool_actions`, `forbidden_tool_actions`, `target_agents`, `target_models`, `steps` and the optional `evals` — and refuses any other key. Each eval entry has `id`, `prompt` and `grader`. The ported prompt render emits one row per required tool action, one per forbidden tool action and one per declared eval row; an eval row keeps its `grader` mapping unchanged and serialises with the owner's JSON form (sorted keys, one row per line), so the comparison stays byte-exact with the owner compile.

## Refusal codes

The port refuses with the owner's codes: `SPEC_UNKNOWN_KEY` for a key the owner model does not define, including an unknown key inside an eval entry; `SPEC_STEP_INCOMPLETE` for an eval entry lacking `id`, `prompt` or `grader`, or for a `grader` that is not a mapping. A folder that differs from the compiled output fails with `SKILL_COMPILE_STALE` and names the skill.

## Authoritative types

The typed model and the compiler live in `universal_skills/skill_spec.py` and `scripts/compile_skill_spec.py` in universal-skills, owned by rows `US-CONTENT-R009.1`, `US-CONTENT-R009.2`, `US-CONTENT-R009.3` and `US-CONTENT-R009.7`. The port is `pipelines_hooks/connector/skill_checks/compile.py` in this repository; it parses in process and starts no model and no network call.

## Test vectors

`tests/hooks/test_connector_skills.py::test_a_stale_compiled_skill_fails_and_is_named` holds the freshness vector. `tests/hooks/test_connector_skills.py::test_an_eval_row_compiles_into_the_prompts_and_a_bad_entry_refuses` holds the eval-row vector: a declared eval compiles into `prompts.jsonl` with its grader unchanged, and an entry lacking `id`, `prompt` or `grader` refuses with `SPEC_STEP_INCOMPLETE`.
