# Local deployment audit

Reviewed upstream main at `d230ee2` after PR #23. The application passed
local functional checks. Docker runtime validation and historical data
remediation remain open. Limit deployment to trusted local environments.

## Checks and fixes

- Authentication uses bcrypt, a required JWT secret and expiry checks.
  The backend checks current account identity and role on each protected
  request. Pending accounts cannot use protected routes. Verify identity
  independently before approving password registrations.
- Employees share the document corpus. Admins control uploads, deletion,
  account approvals and role changes. Chat history uses both account ID
  and email. Workspace metrics omit question text. The shared corpus is
  unsuitable for documents that require separate department permissions.
- Two regression tests first reproduced missing cache controls and rejected
  question text reflected in validation errors. API responses now request
  `Cache-Control: no-store` and chat validation returns a generic 422.
  This does not erase browser state, stored questions or backups.
- The post-fix offline backend suite passed 94/94 tests. Coverage includes
  role changes, JWT rejection, conversation isolation, upload validation,
  restart and rollback, deletion during inference, citation grounding,
  hybrid retrieval, reranking, provider errors and SQLite health.
  This is a test count. No line-coverage percentage was measured.
- The local MiniLM and Qwen3 4B smoke check passed two cited answers
  and one abstention on disposable data. Offline verification reproduced
  the scores for 64 saved benchmark rows and four summaries. The full
  benchmark was not rerun.
- [Upstream CI](https://github.com/charan-2705/AI-COMPANY-BRAIN/actions/runs/53248730152)
  passed locked setup, export checks, tests, frontend lint/build, npm audit
  and uv audits for Linux and Windows. That run predates the local fixes.
  CI uses offline model substitutes and skips private repositories.

## Historical data and response

The local non-shallow checkout contained 68 reachable commits at review.
The review checked tracked paths, historical object signatures, credential
patterns and aggregate SQLite counts in memory. No current tracked database,
private environment file or uploaded document was found. Pattern checks
cannot rule out arbitrary secrets or copies in other clones and forks.

Five historical SQLite snapshots included account and document metadata.
Two contained users, with up to three rows in one snapshot and two bcrypt
hashes in each populated snapshot. These counts may overlap. The historical
chat tables inspected were empty. One uploaded text file and a legacy signing
key fallback were also present. Both historical environment files were empty.
No credential values or user records are reproduced here.

1. Treat historical data as exposed. Privately identify affected owners,
   verify whether records were real, notify them as appropriate and review
   the uploaded material for information requiring further action.
2. Replace any reused signing secret with a fresh independent key in each
   deployment, restart all workers and require sign-in again. Suspend
   affected password accounts pending identity verification and password
   replacement. Replace reused passwords elsewhere. The role controls
   alone do not reset a password.
3. Review forks, clones, logs and backups with their owners. Restrict access
   to remaining copies where possible. Keep secrets and local storage
   ignored, scan before publishing and enable repository secret scanning
   where available. Removing files from the current tree leaves old commits
   accessible. No history was rewritten or credentials changed in this audit.

## Deployment gate

Docker was unavailable. Static checks covered Compose YAML, health checks,
loopback publishing, the required secret, shared Ollama network namespace
and named volumes. The API health test verified a sanitized 503 when the
database is unavailable. Container builds, model readiness inside Docker
and persistence across restart are unverified.

Before deployment, follow the [Docker guide](README.md#local-docker-deployment)
in a disposable workspace. Confirm all services are healthy, test a cited
answer, restart the stack with its volumes, verify history and retrieval,
then delete the test source and confirm it no longer appears. Protect
SQLite, uploads and backups with host access controls and disk encryption.
Use trusted uploads only. The parsers do not provide malware isolation.
