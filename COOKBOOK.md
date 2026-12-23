# COOKBOOK.md — the query cookbook

The registry is data — the questions answer by one-liners, not by reading
docs. Every query here is verified against this repository's registry
(re-verified 2026-11-28: 16 live tasks, 32 pt).

## The stack

For the whole join — every task with its derived state and dates — there
is `jear export --format csv` (spreadsheets) and `--format json`
(integrations); no yq needed for that.

For everything below, the registry file itself is enough:
`yq` (mikefarah — `brew install yq`) converts YAML→JSON, `jq` aggregates:

```sh
yq -o=json .jearless/tasks.yml | jq '<query>'
```

Archive files live next to the registry and share its shape, so the same
queries work against them — for example the tasks archived at a release:

```sh
yq -o=json .jearless/archive_v1.0.0.yml | jq '[.tasks[][]] | length'
```

`yq` reads one file at a time, so a total across every archive is a shell
loop — here the number of tasks archived to date:

```sh
for f in .jearless/archive_*.yml; do yq -o=json "$f" | jq '[.tasks[][]] | length'; done | jq -s 'add'
```

The registry plus the archives is what jearless calls the union — the
identity of every task ever recorded, which `jear report` reads.

## The questions

### Total effort (points across the live registry)

```sh
yq -o=json .jearless/tasks.yml | jq '[.tasks[][] | select(.story_points) | .story_points] | add'
```

### Effort per project

```sh
yq -o=json .jearless/tasks.yml | jq '.tasks | to_entries | map({(.key): ([.value[] | select(.story_points) | .story_points] | add)})'
```

### Task count

```sh
yq -o=json .jearless/tasks.yml | jq '[.tasks[][]] | length'
```

### Tasks with dependencies (blocked candidates)

```sh
yq -o=json .jearless/tasks.yml | jq '[.tasks[][] | select(.depends_on) | {id, summary, depends_on}]'
```

### The big ones (≥3 pt)

```sh
yq -o=json .jearless/tasks.yml | jq '[.tasks[][] | select(.story_points >= 3) | {id, summary, story_points}]'
```

## jmespath: extraction yes, aggregation no

jmespath is the portable extraction language (ecosystem: AWS CLI, GitHub),
and extraction works:

```text
tasks.*[*].story_points      # every story point, flattened
tasks.*[?depends_on]         # entries carrying depends_on
```

But two hard limits were verified empirically on the python lib (1.1.0):
a literal array (`sum([1,2,3])`) does not parse — the grammar has no
multi-element literal arrays — and `sum()` over a hash-wildcard projection
raises a type error ("received: list"). Aggregation lives in jq; jmespath
is the portability layer, not the calculator.

## The CI fence — proving a refactor changed nothing (task tooling/99)

A CI refactor is safe when the fully merged config is canonically identical
to the target branch. Produce the two snapshots your forge's way, then:

```console
jear ci diff before.yml after.yml
# exit 0 — canonically identical (a job-order note may ride along);
# exit 1 — the differences, on stdout: added, lost, changed
```

The compare is forge-agnostic and offline: it speaks both dialects (GitLab's
root-level jobs beside the reserved keywords, and GitHub's `jobs:` wrapper),
treats the root-key order as cosmetic and the jobs' order as the
include-order contract — a reorder is a note, never a failure.

- **GitLab**: the merged config comes from the lint endpoint (self-hosted:
  the host is your remote's host; the project path is url-encoded):

```console
curl -s -X POST -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"include_merged_yaml": true, "dry_run": true, "ref": "main",
          "content": "<your branch's .gitlab-ci.yml>"}' \
     "https://gitlab.example.com/api/v4/projects/<project>%2Fpath/ci/lint"
```

- **GitHub**: the workflows are plain files — no include machinery, so the
  snapshot IS the directory, diffed per file:

```console
for f in .github/workflows/*.yml; do
  jear ci diff "/tmp/before/$(basename "$f")" "$f" || FAIL=1
done
[ -z "$FAIL" ] && echo fence-green
```

The fence runs before the refactor's MR merges; the changelog and release
discipline around it are the house flow — `jear release` generates the
changelog at close, and the doctor keeps main's history attributed.

## The release page — the notes derive from history (task tooling/108)

A tag says "Release vX" and nothing else until the notes reach it. They are
derived, never read back from a file:

```console
jear changelog --latest --notes > notes.md
# the last release: the range between the two newest reachable tags,
# the delivered tasks named by their merges and worded by the registry
# at that tag. On a tag's own checkout the range is THAT release —
# one command serves the CI job on a fresh tag and a backfill.
```

The stored `CHANGELOG.md` section is only a printout of the same derivation:
it is frozen when the release branch is cut and goes stale the moment main
is merged into that branch later (v1.21.18 shipped a fix its own section
never listed). `jear release --finalize` writes this body into the tag's
annotation; the page below carries the same text.

### GitHub

The live example is this repository's `publish` workflow: a `notes` job
beside the PyPI upload, on the same tag push. `fetch-depth: 0` (the previous
tag must be fetched), `pip install .`, the command above, the compare link
composed from `$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/compare/<prev>...<tag>`,
then `gh release create <tag> --notes-file notes.md`. An existing page is
left as it is; a tag with no range fails loudly. The job holds
`contents: write` and nothing else — a page is a forge object, no ref is
written, and the tag itself stays `jear release --finalize`'s.

### GitLab

The same body through the `release` keyword, on the tag pipeline:

```yaml
release-notes:
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  rules:
    - if: $CI_COMMIT_TAG
  script:
    - PREV=$(git describe --tags --abbrev=0 "$CI_COMMIT_TAG^" 2>/dev/null || true)
    - jear changelog --latest --notes > notes.md
    - 'if [ -n "$PREV" ]; then echo ""; echo "**Full changelog**: $CI_PROJECT_URL/-/compare/$PREV...$CI_COMMIT_TAG" >> notes.md; fi'
  release:
    tag_name: $CI_COMMIT_TAG
    name: "Release $CI_COMMIT_TAG"
    description: notes.md
```

The compare link is a paragraph of its own after the notes — the blank line
matters, or markdown glues the link to the last entry — and it is composed
from the forge's own variables: forge URLs never enter the tool. What is
instance-specific and must be verified on the first real release: the
`release-cli` image (mirror it into the house registry when the instance
cannot reach the upstream one, or call the Releases API with a project
token instead), the `description: <file>` form, a shallow runner clone
(`GIT_DEPTH` — the tags must be fetched), and the jearless version in the
pipeline (`--latest` needs this one).

### Backfilling old tags

Check the tag out, run the same command, publish with `--latest=false` so
the "Latest" badge stays on the newest release. The old annotations are
never rewritten — the page is where an old release gets its notes.
