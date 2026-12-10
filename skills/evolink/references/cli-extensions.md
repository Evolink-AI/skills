# CLI discovery and delivery extensions

Read this only when comparing models, retrieving schemas, searching model references, querying known task batches or downloading several results.

Use `<command> --help --json` for a machine-readable description of a command, its option enums, bounds and defaults. Help is local and needs no sign-in. `capability_unavailable` means the installed CLI lacks the operation or the input field: report that a CLI update is required, and do not silently drop a requested filter.

## Model discovery

```sh
evolink models recommend --type video --references image --query "product demo" --json
evolink models schema MODEL --json
evolink docs search --query voice_prompt --type audio --json
evolink models search --type video --page 2 --limit 20 --json
```

Recommendations filter currently available, documented models by output type, search keywords and documented reference inputs. Explain the returned selection reasons; they do not establish quality, popularity or the newest release. Starting rates are not quotes: read the model's parameters and quote the actual task input before any paid run. Never drop a required reference kind to get a recommendation.

Model schemas are bundled official OpenAPI references with a source commit. `input_schema` keeps nested schema definitions, and the runtime constraints in `constraints` and `schema_info` also apply. `response_schema` describes the submission response, which can be an asynchronous task receipt; it does not promise that every final output appears in that schema. Report unresolved references and unavailable schemas. Documentation search indexes model titles, IDs and parameter excerpts, not the whole live site.

## Batch recovery and resource results

```sh
evolink tasks batch --ids TASK_A,TASK_B --json
evolink tasks list --model MODEL --page 2 --limit 50 --json
```

`tasks batch` removes duplicates from up to 50 task IDs and reports `missing`; it also collects the tasks of a batch quote. Missing, foreign or expired IDs must not trigger an automatic new generation. Keep `outputs` when a task returns a reusable `voice`, `voice_id`, `persona_id` or `result_id`, and check the next model's actual input parameter before passing it on.

## All-result downloads

```sh
evolink download TASK_ID --all --output-dir /absolute/results --json
evolink download TASK_ID --all --output-dir /absolute/results --resume --json
```

The optional `--template '{task_id}-{index}.{ext}'` supports `{task_id}`, `{index}`, `{kind}` and `{ext}`. Use a file-name template without directories or unknown placeholders, and keep file names distinct. Each transfer keeps the usual DNS, content and size checks and never overwrites files.

The receipt records paths, sizes and SHA-256 digests in protected local CLI state; it contains no account credentials. Resume with the same task, service, directory and template. Saved files are checked again; modified files are reported and kept. `ok: false`, a nonzero exit code or `delivery_status: partial` mean delivery is incomplete even when `generation_status: completed`. Report the files that succeeded and each result that failed, and recover the remaining downloads without a new paid run. Downloads transfer originals and do not authorize post-processing.
