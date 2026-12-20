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

Discovery, profile edits, title edits and artwork generation maintain these
revisions. After editing public feed JSON by hand, refresh the revisions without
running discovery:

```bash
python scripts/personality_revision.py
```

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
