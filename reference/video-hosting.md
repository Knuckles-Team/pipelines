# Video hosting

Everything that belongs to a project's film lies in one release of that
project and in no git history. The site build copies the files beside the
page. This reference states the rule for every repository with a film
(PIPE-PAGES-R071). The explainer-video skill owns the render: it is offline,
deterministic, and refuses without the skill's audit record.

## Hosting: one dedicated immutable release

Each repository publishes its film as a GitHub release tagged
`film-<version>`. The version counts the films and is independent of the
package version. The release is never marked as the latest one. It carries
these assets:

| Asset | Content |
|---|---|
| `player.json` | The record: title, summary, length, the film as text, and the SHA-256 value and size of each other asset, and `served`, the sizes that the site copies. |
| `captions.vtt` | The captions. |
| `poster.jpg` | The picture before the film plays. |
| `poster-play.jpg` | The same picture with a play sign, for a README and a card. |
| `final.mp4` | The gated master: 1920x1080 at 30 fps, H.264 video and AAC audio. |
| `final-720.mp4` | The smaller film for narrow screens. For a connector film it is the only size that the site serves, of about 6 MB. |
| `audit.jpg` | The audit contact sheet the variety gate passed. |
| `digest.json` | The scene content digest record of the rendered scenes. |

A cut tag is immutable: a new film cuts the next `film-<version>` tag.

The tag never begins with `v`. Package releases start on tags `v*`, so a tag
such as "video-1.0.0" would start one. The digest check refuses such a tag
(`FILM_TAG_UNSOUND`) and a tag that starts any workflow of the repository
(`FILM_TAG_STARTS_WORKFLOW`).

## Showing a film: the site copies the files beside the page

A page does not play the release asset itself. GitHub answers a release asset
with the type `application/octet-stream`, and the signed address behind it
ends after five minutes, so a paused film stops. The site build therefore
reads the assets from

    https://github.com/<org>/<repository>/releases/download/film-<version>/

compares each one with its recorded SHA-256 value and copies the files beside
the page. The site keeps one small list: project, tag, SHA-256 value of
`player.json` and, if the film shows a version that is not out yet, the two
versions of its version line. One edit in that list adds a film, changes the
line or removes it. No project's own Pages deploy carries film bytes.

A published site may hold 1 GB. All films of one site together stay below
800 MB, and the build refuses more. Only the files that are copied count.

A connector film is short, 60 to 75 seconds, and its record names one size in
`served`: `final-720.mp4`. The full size stays in the release. Without
`served` the site copies both sizes.

A README shows `poster-play.jpg` from the site and links the film's page
there.

## Re-rendering on scene change

The scene content digest is the SHA-256 of the canonical JSON of the two
committed scene sources (`script.json` and `scene.json`), hashed in name
order. Canonical JSON uses sorted keys and compact separators, so a
reformat that does not change content does not change the digest.

The repository records the digest in `docs/video/digest.json`:

    {"digest": "<sha256 hex>", "release_tag": "film-<version>"}

A scene edit changes the digest. The repository's bound test fails until the
video re-renders and the digest is recorded again. An unchanged scene never
re-renders. `scripts/video_digest.py` is the reference implementation:

    python scripts/video_digest.py --video-dir docs/video --check

The check refuses `VIDEO_SOURCE_MISSING`, `DIGEST_FILE_MISSING`,
`SCENE_DIGEST_STALE`, `FILM_TAG_UNSOUND` and `FILM_TAG_STARTS_WORKFLOW`.

## Cutting a video release

1. Render offline with the explainer-video skill build driver. The driver
   refuses without the skill's audit record: the variety, leak, caption and
   claim gates all passed.
2. Record the scene content digest in `docs/video/digest.json` with the new
   release tag.
3. Verify the tree: the digest check passes on the committed sources and the
   release tag.
4. Create the release `film-<version>` at the current commit, not as the
   latest one, and upload the assets.
5. Add the film to the list of the site, or change its tag and digest there.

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

The block is filled when the film's page on the site answers, and the registry
entry gains its video URL.
A repository never links a video that is not published.

## Relationship to the Pages render path

PIPE-PAGES-R068.3 renders a repository video inside the Pages deploy of that
repository and copies the outputs into its artifact. That path is an opt-in
input and off by default. This reference retires it for the fleet: only the
one site that shows the films carries their bytes.
