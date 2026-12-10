# Ad Rebuild with the EvoLink CLI

The CLI must be signed in: `evolink balance --json` succeeds. If it reports `login_required`, ask the user to run `evolink auth login`, then stop until it is done. If `evolink workflow rules ad-rebuild --json` reports `workflow_unavailable`, the workflow is not offered for this login yet: say so and stop.

## Commands

The rules name EvoLink tools. With the CLI, run these commands instead:

| The rules say | Run |
|---|---|
| `get_media_workflow` | `evolink workflow rules ad-rebuild [--section ID] --run RUN_ID --json` (leave `--run` out only on the first call) |
| `get_media_workflow` with `estimate` | `evolink workflow estimate ad-rebuild --run RUN_ID --seconds N --keyframes N [--quality 480p\|720p\|1080p\|4k] [--aspect-ratio 9:16] [--creator-images N] --json` |
| `analyze_video` | `evolink video analyze FILE_URL --run RUN_ID --step STEP --purpose breakdown\|sound\|compare [--target-file FILE] [--attempt N] --json` |
| `get_video_analysis` | `evolink video analysis ANALYSIS_ID --json` |
| `upload_file`, `prepare_upload` | `evolink upload /absolute/path --json` |
| `search_models`, `get_model` | `evolink models search --query TEXT --json`, `evolink models show MODEL --json` |
| `record_workflow_delivery` | Once a completed video is chosen for delivery, run `evolink workflow deliver TASK_ID --run RUN_ID --json`. |
| `generate_workflow_media` | Bind each workflow generation with `evolink estimate --model MODEL --input-file FILE --run RUN_ID --step STEP --json`. Submit the approved quote with `evolink generate image\|video\|audio --quote ID --confirm --json`. Refresh and resume keep the original binding. |
| `estimate_cost` | `evolink estimate --model MODEL --input-file FILE --json` |
| `generate_image`, `generate_video`, `generate_audio` | `evolink generate image\|video\|audio --quote ID --confirm --json` |
| `get_task`, `list_tasks` | `evolink tasks get\|wait\|list\|batch ... --json` |
| `check_balance` | `evolink balance --json` |
| `make_frames` | not in the CLI: use local ffmpeg |

The first `workflow rules` answer returns a `run_id` and the list of sections. Pass that `run_id` with `--run` on every later `workflow` and `video` command of the same rebuild, and fetch each section when you reach its step.

For a comparison (`--purpose compare`), write the whole-ad target sheet and timeline to a text file and pass it with `--target-file`.

For acceptance of an EvoLink video task, pass its task ID as the video argument to `evolink video analyze`. For an uploaded reference, pass the file link.

Frames, crops and contact sheets: use local ffmpeg and ffprobe. If they are missing, ask before installing them.

## If a video read fails

Follow the next step in the error. Repeat exactly the same command when it says so: a finished read is returned again instead of being read twice. Add `--attempt 2` only when the error says to raise the attempt.

## After a restart

If the terminal or the conversation restarts, fetch the rules again with the same `--run`, and look for submitted tasks with `evolink tasks list --json` before submitting anything again.
