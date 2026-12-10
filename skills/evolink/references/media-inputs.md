# Media inputs

Use these notes when the request is an image edit, a video with reference media, speech or music. The quote, approval, recovery and delivery steps in SKILL.md still apply to every task. The live catalog decides what a model supports: never invent input fields, and never infer quality from search order.

## Images

- For a new image, read the chosen model's parameters, supported sizes and output count.
- For an edit, make sure the source image is a readable local file or a public URL. Upload local files once (MCP `upload_file` or `prepare_upload`; CLI `evolink upload`), then pass the returned URL through the model's documented image-reference field.
- Describe the change and what must stay the same. Choose a model that supports those reference inputs; do not turn an edit into an unrelated text-to-image request.

## Video with reference media

- Decide whether the user needs text-to-video, an image as the first frame, several reference images or an existing video as input. Read the model's documented roles and limits before uploading or quoting.
- Keep duration, resolution, aspect ratio and sound explicit when the model supports them.
- Report partial estimates as partial, not as totals.
- Some image and video models refuse inputs that look like real people. Report a refusal; never reword a prompt to get past review.

## Speech and music

- For speech, tell text-to-speech apart from an edit of supplied audio. Use only documented voice and language options; a voice name does not prove support for cloning or a reference voice.
- For music, settle instrumental versus vocals and the intended style. Send lyrics, title, duration or other controls only when the selected model supports them.

## Several outputs

Keep each quote bound to its exact inputs; the approval covers the concrete quoted outputs. For several outputs of one model, prefer one batch quote, whose quote ID also finishes or recovers the whole batch. Otherwise record each quote and task ID separately, so that a lost reply can be recovered without submitting duplicate tasks. If a task is already running, waiting for it or downloading its results does not authorize another generation.
