# CI Pipeline Questions

Sources: team.md (Way of Working Q1, Q2, Q10; Deployment Q3, Q9), `construction/u2-quality-gates/code-generation/code-summary.md`, `construction/build-and-test/test-results.md` and `cross-unit-traceability.md`, and `.github/workflows/ci.yml` as it is now.

The person had already settled every question at practices discovery (team.md), and u2 built the pipeline, so none was put to them again. Each answer below cites its source.

## Q1. What CI tool is in use?
A. GitHub Actions
B. AWS CodePipeline / CodeBuild
C. Jenkins
X. Other (please specify)

[Answer]: A. team.md, Deployment (Q3): the workflow lives in `FDE_new/.github/workflows/` and its jobs run in `support-agent/`.

## Q2. What is the branch strategy?
A. Trunk-based on `main`; squash-merged unit branches, pushed straight to `main`, no pull requests
B. GitFlow with release branches
X. Other (please specify)

[Answer]: A. team.md, Way of Working (Q1, Q2).

## Q3. Which quality gates are required before merge?
A. The local check script (`check.sh`, run by the pre-commit/pre-push hook) blocks the merge; CI re-runs the same checks after each push as a non-blocking safety net
B. CI must pass before merge
X. Other (please specify)

[Answer]: A. team.md, Way of Working (Q10).

## Q4. Which artifact repositories are used?
A. None. There is no cloud deploy in this work; images are built locally by Compose
B. ECR / CodeArtifact / S3
X. Other (please specify)

[Answer]: A. team.md, Deployment (Q9): the Operation phase is skipped, and a cloud plan is written with no live deploy.
