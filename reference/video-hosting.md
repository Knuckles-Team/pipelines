# Video hosting

A repository's explainer video publishes as a release asset and never inside
the Pages artifact. This reference states the hosting rule every repository
with a video follows (PIPE-PAGES-R071). The explainer-video skill owns the
render: it is offline, deterministic, and refuses without the skill's audit
record.

## Hosting: one dedicated immutable release

Each repository publishes its video as a GitHub release tagged
`video-<version>`. The version counts the video channel and is independent of
the package version. The release carries exactly four assets:

| Asset | Content |
|---|---|
| `final.mp4` | The gated master: 1920x1080 at 30 fps, H.264 video and AAC audio. |
| `poster.png` | The poster frame for embeds. |
| `audit.jpg` | The audit contact sheet the variety gate passed. |
| `digest.json` | The scene content digest record of the rendered scenes. |

A cut tag is immutable: a new video change cuts the next `video-<version>`
tag. The video release never runs inside a Pages deploy, and the Pages
artifact carries zero video bytes.

## Embedding by release asset URL

The README and the Pages pages embed the video by linking the release
assets: the poster image and a link to the MP4. The URL pattern is:

    https://github.com/<org>/<repository>/releases/download/video-<version>/final.mp4

A Pages page embeds the poster at the same base path with `poster.png`. No
page copies video bytes into the Pages artifact; the deploy stays text and
images.

## Re-rendering on scene change

The scene content digest is the SHA-256 of the canonical JSON of the two
committed scene sources (`script.json` and `scene.json`), hashed in name
order. Canonical JSON uses sorted keys and compact separators, so a
reformat that does not change content does not change the digest.

The repository records the digest in `docs/video/digest.json`:

    {"digest": "<sha256 hex>", "release_tag": "video-<version>"}

A scene edit changes the digest. The repository's bound test fails until the
video re-renders and the digest is recorded again. An unchanged scene never
re-renders. `scripts/video_digest.py` is the reference implementation:

    python scripts/video_digest.py --video-dir docs/video --check

The check refuses `VIDEO_SOURCE_MISSING`, `DIGEST_FILE_MISSING` and
`SCENE_DIGEST_STALE`.

## Cutting a video release

1. Render offline with the explainer-video skill build driver. The driver
   refuses without the skill's audit record: the variety, leak, caption and
   claim gates all passed.
2. Record the scene content digest in `docs/video/digest.json` with the new
   release tag.
3. Verify the tree: the digest check passes on the committed sources.
4. Create the release `video-<version>` at the current commit and upload the
   four assets.
5. Point the README and the Pages embed at the new release asset URL.

## One central source, no per-repository video files

The explainer-video skill owns the whole render (PIPE-PAGES-R071.6). Its
driver reads what a project already publishes: the connector's own tool list
with read-only marks, package metadata, prompts and the README, plus a captured
real run and at most one optional story file. A repository does not carry a
render script, a spec family, a video test or per-repository scene files; the
digest file and `scripts/video_digest.py` keep working for repositories that
already have them until the central publisher takes the digest over.

Gates (PIPE-PAGES-R071.7). A release is cut only when the driver's text gates
(RETIRED_NAME, JARGON, READING_LEVEL, UNGROUNDED, DEAD_LINK, CODE_NOT_RUN) and
frame gates (EMPTY_FRAME, CLIPPED, OVERLAP, HALF_FADED, STALE_FRAME,
REPEATED_VIEW) pass and a reviewer other than the author has read the readable
contact sheet. The release records the reviewer and the contact sheet digest.

## The marked README video block

A README holds an empty marked block until the release asset answers
(PIPE-PAGES-R071.8):

    <!-- video:start -->
    <!-- video:end -->

The publisher requests the `final.mp4` asset URL; only on success does it write
the link between the markers, and the registry entry gains its video URL. A
repository never links a video that is not published.

## Relationship to the Pages render path

PIPE-PAGES-R068.3 renders a repository video inside the Pages deploy and
copies the outputs into the site artifact. That path is an opt-in input and
off by default. Adopting this reference retires it for the fleet: video bytes
never enter the Pages artifact and every deploy carries zero video bytes.
Until the owner adopts this rule, PIPE-PAGES-R068.3 stays the live opt-in
rule.
