# Functional code taxonomy

Use this guide to decide whether logic belongs in a shared `src/lib/` module or stays in one pipeline, investigation, tool or experiment.

## Modules

Add one section for each shared module when you create it. Give the purpose, the first scripts it replaces and the status.

### `src/lib/logging/`

`src/lib/logging/` owns the logging set-up of every entry point: `init_logging(slug)` configures the root logger once and binds a flow-correlation id. `redact_params` masks values that are not on an
allow-list. `dated_logs` names and prunes one log file for each day. Status: implemented.

## Shared vs. specific test

Logic belongs in `src/lib/` if and only if it operates on a domain mechanism: a technical concern that stays the same for each case, pipeline or tool. Examples are query execution, file input and
output, a parser for one file format, and a resolver for config paths. Logic stays in the `scripts/` of one project when it encodes a business rule of one case: which fields matter for this ticket,
what is an anomaly for this customer, or how to title this report.

Do not ask whether another project has similar code. That is only evidence that a shared module is overdue. Ask whether a second, unrelated project could need the same logic to answer a different
question. If yes, write or extract the logic in `src/lib/`, whichever project needs it first.

## Which category consumes which module

| Project category (`docs/guides/project-taxonomy.md`) | Modules it typically imports |
|---|---|
| Pipeline | The I/O and rendering modules, plus `logging`. |
| Investigation | The I/O, parsing and rendering modules, plus `logging`. |
| Tool | Whatever its interface needs. It imports the shared client, and does not own its own copy. |
| Experiment | The shared module that matches the question. It imports and does not re-implement. |

`queries/` owns the query text (parameterized templates, see `docs/guides/query-catalog.md`). `src/lib/` owns the code that runs a query. A template is a string that you pass to the shared client.

## Cross-project script registry

Before you write a new script in `investigations/*/scripts`, `experiments/*/scripts` or `scripts/`, search `CODE_REGISTRY.md` and `src/lib/*` for the concrete operation, for example "write a CSV
report". Search for the operation, not for the project name. When you find a near-match, apply the shared vs. specific test: reuse or promote it to `src/lib/` if it is a domain mechanism, and keep it
local only if it is a business rule of one case.

A rule of convention alone does not stop duplicates. A searchable inventory plus a mandatory duplicate check makes reuse the fast path. Regenerate the inventory with `python
scripts/dev/generate_code_registry.py`.
