<img width="1016" height="704" alt="image" src="https://github.com/user-attachments/assets/634c8463-9354-474b-bdf7-28f40dfafd42" />

## App changelog

The public Android release notes live in [`changelog/index.html`](changelog/index.html)
at `/changelog/`. Add a Gitmoji to each release item and update the testing-track
labels when versions are promoted in Google Play Console.

## Public personality feeds

The version-1 personality index and individual feeds include an optional
`revision` content hash. Matching index and feed revisions let consumers skip
unchanged feeds. Revisions cover episodes and feed metadata, including
corrections that do not change the episode count; `updatedAt` and the revision
field itself are excluded. Existing clients can continue reading the same
`/data/v1/` URLs.

Index entries also include optional `latest_episode_pub_date` metadata: the
latest valid original publication date in the published personality feed, or
`null` when no dated episode exists. This is separate from catalog `updatedAt`
and episode discovery dates. Clients can sort discovery views without fetching
every feed. Index storage order remains unchanged. Website snapshots carry the
same optional field and older snapshots remain supported.
Publish the updated website snapshot validator before deploying a producer that
emits this field, since older publication jobs reject unknown card fields.

Discovery, profile edits, title edits and artwork generation maintain these
revisions. After editing public feed JSON by hand, refresh the revisions without
running discovery:

```bash
python scripts/personality_revision.py
```

## Personality artwork

`artwork_url` remains the full-size, 3000 × 3000 PNG master. Existing feed
consumers and links to original artwork remain compatible. For PodGod-hosted
masters with a version parameter, clients can request precomputed WebP copies:

```text
Master: https://podgod.ca/data/v1/personalities/art/<id>.png?v=<revision>
Copy:   https://podgod.ca/artwork/personalities/webp-v1/<id>-<revision>-<size>.webp
```

`revision` is the existing eight-character lowercase hex artwork revision;
`size` is 256, 512, or 1024. These are square, RGB WebP files encoded at quality
82, method 6, resized with Lanczos. The website uses responsive sources; small
thumbnails use 256 pixels and larger displays use 512 or 1024. External artwork
and masters without a recognized revision must keep their original URL. Copies
live outside the feed API paths so the website CDN serves them directly.

Artwork generation creates all three copies before updating feed references.
The creation, edit, and replacement workflows commit the copies with the master.
Keep copies of earlier revisions available for cached catalogs. If the encoding
recipe changes, introduce a new recipe directory instead of overwriting cached
variants. Publish these static files before deploying clients that select them.

Backfill existing masters without changing portraits, credits, or feeds:

```bash
python scripts/personality_artwork.py
python scripts/personality_artwork.py --check
```

Only Pillow with WebP support is needed for this command. It does not download
photos or run background removal. `artwork.js` provides browser URL selection.

## Discovery diagnostics

Daily updates and personality creation/history searches retain successful
results when a catalog or podcast feed request fails. Each invocation emits a
`Podcast discovery report` GitHub annotation: red errors for failed requests,
or a notice confirming zero errors. The annotation includes the total count,
provider, personality, search query, HTTP status, and `Retry-After` when supplied.
It does not change the script's successful exit status for partial discovery.
Empty searches caused by request errors remain drafts for review.

`--error-report PATH` additionally saves the full version-1 JSON report outside
the public feeds. The workflows use a file in `RUNNER_TEMP`; no diagnostic
fields are added to the `/data/v1/` feed contract.
