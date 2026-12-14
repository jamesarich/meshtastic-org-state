# Field reference

All files carry `generation`, `generatedAt` and `schemaVersion`. Files from one run share a `generation`; if two differ, the fetch straddled a publish, so fetch again.

## Contents

- Open PR fields
- Open issue fields
- Queues and what each detector checks
- `state/index.json`
- `state/protobufs.json`
- `state/changes.json`
- `state/health.json` and `state/trends.json`
- What the snapshot cannot see

## Open PR fields (`state/repos/<repo>.json` → `prs[]`)

| Field | Meaning |
|---|---|
| `n`, `sha`, `base` | number, head commit, base branch |
| `draft`, `fork` | draft; opened from a fork |
| `c`, `u` | created, last updated (dates) |
| `who` | `insider` (has merged another person's PR in a swept repo in 90 days), `outsider`, `bot`, `unknown` |
| `ms` | GitHub merge state as the collector's token sees it: `CLEAN`, `BLOCKED`, `BEHIND`, `DIRTY` (conflict), `UNSTABLE`, `UNKNOWN`. A maintainer may see `CLEAN` where this says `BLOCKED` |
| `ci` | check rollup at head: `SUCCESS`, `FAILURE`, `ERROR`, `PENDING`, `EXPECTED`, or null for none |
| `rv` | review at the current head: `approved` (by someone with merge evidence), `unverified` (approved, approver's rights not in evidence), `stale` (approved an older commit), `changes`, `none` |
| `th` | unresolved review threads |
| `hr` | a person other than the author has submitted a review; null when the list was cut short. A comment outside a review does not count |
| `wa` | fork PR whose workflow run waits for a maintainer's approval |
| `noCi` | fork PR with no check at head and none waiting |
| `land` | `candidate`, `unknown`, or null |
| `mv` | whose move: `author`, `reviewer`, `merger`, `maintainer` |
| `q` | days since a person last commented, reviewed or pushed |
| `closes`, `closesOther` | issues it closes in swept repos; a count of those elsewhere |
| `partial` | fields that are lower bounds because a list was cut short |
| `untrusted` | `title`, `labels`, `milestone`, `author`, `paths` (top-level directories touched) |

`mv` rules, in order: `maintainer` if `wa`; `author` if draft, changes requested, failing checks, a conflict or open threads; `merger` if `rv` is `approved`; otherwise `reviewer`. A PR that is merely behind its base, or whose CI is still running, reads as `reviewer`.

## Open issue fields (`issues[]`)

`n`, `who`, `c`, `u`, `q` (days since a person last commented), `ut` (untriaged: true, false, or null for unknown), `untrusted` (`title`, `labels`, `milestone`).

`merged[]` and `closed[]` hold PRs merged or closed in the last 30 days: `n`, `at`, and for merged `base`, `sha` and `rel`.

- `rel`: the first release holding the merged PR: `{tag, ch, by}`. `ch` is firmware's channel (`alpha`, `beta`, `stable`) or elsewhere `prerelease` or `release`. `by` is `sha` when the merge commit is in the release, `ref` when only a commit whose subject carries `(#n)` is, as a cherry-pick or backport writes it. `null` means no release published since the merge holds it. `"unknown"` means a release that might hold it was too large to read whole, or the scan failed.
- Only releases with a version in the tag count. A rolling tag such as `snapshot` is not a release here.
- `mergeTargets`: `[{base, n}]`, the four branches most merged PRs landed on in 30 days. Evidence of where the repo takes work, not a policy.

`ms: "UNKNOWN"` means GitHub had not worked out the merge state when the repo was read; the PR then lists `ms` under `partial`. Such a PR cannot be a land-now candidate, and a conflict on it is not yet seen, so its `mv` may say `reviewer` where `author` is true. `health.totals.mergeStateUnknown` counts them; when it is large, do not quote whose-move counts without saying so.

`ft` on an open PR: `waiting` is an author's first PR to the repo that nobody with merge evidence has commented on or reviewed; `answered` is a first PR someone has; `no` is not a first PR; `null` is unknown. First means the `first-contribution` label, or no merged PR by that author in the repo. The reply check reads the last five comments and the latest reviews, so a long thread with no maintainer in view is `null`.

## Queues and what each detector checks

| Queue | File | Checks | Can be wrong when |
|---|---|---|---|
| `landNow` | queues | not a draft, approved at head by someone with merge evidence, no changes requested, rollup green, no open threads, merge state `CLEAN` | a human hold, a ruleset the token cannot see, or a merge queue is in the way |
| `landUnknown` | queues | passes all of the above that the token can see | the approver has no merge rights, or the branch is blocked for everyone |
| `awaitingCi` | queues | fork PR with a check suite at head needing approval | approved since the repo was last read |
| `forkNoCi` | queues | fork PR with no check at head | the repo has no CI for that path |
| `needsReview` | health | open, not a draft, not opened by a bot, no submitted review from a person other than the author | a maintainer replied in the conversation instead of reviewing |
| `stale` | health | not a draft and `q` over the repo's limit (30 days by default) | the last human event was something other than a comment, review or push |
| `untriaged` | health | opened since the repo's last full release (held between 14 and 90 days back), not by a maintainer or bot, not labeled a feature request, no assignee, milestone, label beyond `bug`/`triage`, or reply from someone with merge evidence | a maintainer read it and chose to leave it |
| `closeCandidates` | health | an open issue a merged PR says it closes; `default` says whether the merge reached the default branch | merged into a feature branch (`default: false`), or reopened on purpose |

Queue lists in `health.json` hold the 40 oldest rows; `totals` counts all of them.

## `state/index.json`

- `repos.<name>`: `readAt`, `ci` (default-branch rollup), `counts`, `outsiderWait`, `release` (`full`, `prerelease`), `files` (the repo document's parts), `rules`.
- `rules`: `defaultBranch`, `merge` (allowed methods), `mergeQueue`, `autoMerge`, `requiredApprovals`, `requiredChecks` (a count; names under `untrusted.checks`), `codeowners`. Any of these can be `"unknown"`.
- `pins[]`: `consumer`, `source`, `how` (`submodule`, `maven`, `vendored copy`, `archive commit`, `version file`), `at` (nearest tag), `ahead`, `behind`, `commit`.
- `channels`: `firmwareChannels` (alpha, beta, stable tags), `playStore`, `appStore`, `pypi`.
- `totals`, `health`, `flow`: org-wide counts.
- `insiders`: how many logins have merge evidence. The logins themselves are not published.

## `state/protobufs.json`

- `nextFree.<Scope>`: one past the highest number used or reserved on the default branch; null when an open-ended reservation leaves nothing above. Scopes are dotted (`Config.LoRaConfig.RegionCode`). It is the right answer for a message's next field. It is the wrong answer for an enum with numbering conventions: `PortNum` keeps 256 to 511 for private apps, so its `nextFree` of 512 is not a number to take.
- `used.<Scope>`: `[low, high]` runs the default branch uses or reserves, published for scopes an open PR touches. For an enum, pick from a gap in `used` that no open claim wants, inside the range the `.proto` file's own comments assign to your kind of entry; read that file before recommending a number.
- `claims[]`: `pr`, `scope`, `n`, `taken` (the default branch has since used or reserved that number, so the PR must renumber), `untrusted.name`. A claim is a number the PR adds over its merge base.
- `collisions[]`: `scope`, `n`, `prs` (two or more open PRs giving that number different names).
- `unread[]`: open PRs whose proto files could not be read; their claims are missing, so "no collision" is not proven for them.
- `available: false` means none of it was readable this run.

## `state/changes.json`

- `firmwareLine`: `branch` (the release line), `default`, `ahead`/`behind` (commits), `developOnly` (PR numbers merged to the default branch and not on the release branch), `backported`, `openAgainstBranch`, `sinceTag`, `partial` (the commit list was cut short, so `developOnly` is a lower bound).
- `wire[]`: a protobufs PR (`n`, `state`, `at`) and `links` to PRs in other swept repos that reference it. Thin outside protobufs: most cross-repo work is not cross-referenced.
- `alignment[]`: open design topics with a `cells` state per platform (`shipped`, `in_progress`, `filed_not_started`, `not_filed`, ...) and `percent`.

- `readiness`: the firmware `line`, its newest release `tag` and `channel`, the `protobufs` commit that release was built on, and per client `{repo, source, version, tag, pin, missing, holds, minFirmware, minDeclared}`. `version` is what `source` (Play Store, App Store, PyPI, GitHub release) offers users; `tag` is the repo's release for it, `null` when none matches. `missing` is the count of protobufs commits the firmware release has that the client release lacks, `holds` is `missing == 0`, both `null` when unknown. `minDeclared: false` means the collector knows of no minimum firmware declared in that client and reads no file for one; `minDeclared: true` with `minFirmware: null` means it could not be read.

## `state/health.json` and `state/trends.json`

- `totals`: `needsReview`, `reviewUnknown`, `stale`, `staleByMove`, `untriaged`, `untriagedUnknown`, `closeCandidates`, `closeOnOtherBranch`, `ciQueued`/`ciRunning` (workflow runs right now, in the `ciQueueRepos` busiest repos only), `defaultBranchFailing`.
- `repos.<name>`: the same per repo, plus `ci` (`default`, `failing`, `pending`, `awaiting`), `sinceRelease`, and `outsiderWait` (`mergedN`, `mergedMedianH`, `mergedP75H`, `openN`, `openMedianD`).
- `trends.json` → `rows[]`: one row a day, 90 days: `org` totals and, per repo with 3 or more outsider PRs, `[openN, openMedianD, mergedN, mergedMedianH, needsReview, stale]`.
- `state/history.json` → `rows[]`: the main totals per run for 48 hours, then one row a day.

## What the snapshot cannot see

Private repos; comment and review text; diffs; who reviewed or who has merge rights; anything behind org membership (some branch rules, draft releases); security advisories; merges older than 30 days; whether a maintainer has decided to hold something.
