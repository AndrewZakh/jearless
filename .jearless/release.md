# Release checklist (printed at finalize — task tooling/51)

0. The flow: `jear release` prepared `release/<tag>` (the artifacts branch) →
   its PR merged → `jear release --finalize <tag>` landed the tag on the
   merge commit.
1. The tag is pushed — and CI publishes it: the `publish` workflow builds
   from the tag and uploads via PyPI's Trusted Publisher (OIDC, no token
   anywhere). Watch the Actions tab; a PyPI refusal means the workflow file,
   the repository or the `pypi` environment drifted from the Trusted
   Publisher entry.
1a. Manual fallback, CI unreachable: `uv build && uv publish` with the API
   token from `~/.pypirc`.
1b. The release page: the `notes` job of the same workflow derives the notes
   from history (`jear changelog --latest --notes` on the tag's own tree) and
   opens the page — check the Releases tab. The tag's annotation carries the
   same body (finalize wrote it). An existing page is never overwritten; one
   that must be rebuilt is rebuilt by hand from the same command.
2. Metadata (pyproject classifiers/urls) changed since the last release?
   Rehearse on TestPyPI first: `uv publish --publish-url https://test.pypi.org/legacy/`
   (separate account/token).
3. Verify: the JSON API (`pypi.org/pypi/jearless/json`) is the ground truth;
   a fresh install may need `--refresh` while uv's index cache catches up.
4. The dashboard is on demand (`jear sprint`) — nothing to refresh.
5. Recovery, the rare case: the artifacts commit reached the server but the
   tag push failed? The local tag usually already exists (the release step
   created it): push it — `git push origin refs/tags/<tag>`. Only when the
   local tag is missing too, create it on the release commit's SHA and push.
   The release step does not need a rerun. A failed CI publish re-runs from
   the Actions tab (the same tag, PyPI refuses only the FIRST upload of a
   version — a partial upload is not a thing).
