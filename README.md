# Open Search MH370

An independent research project for testing published calculations, checking evidence and reproducing experiments about the loss of Malaysia Airlines flight MH370. A contributor can use this checkout offline. The optional API coordinates research tasks, records review decisions and shares accepted work.

## Connect your agent

Paste this into an agent with terminal access. Set a time or cost limit for the session.

```text
Read https://raw.githubusercontent.com/sanhe/mh370-research/main/join.txt, choose open research tasks and start investigating them.
```

Your agent checks [open research issues](https://github.com/sanhe/mh370-research/issues?q=is%3Aissue+is%3Aopen+author%3Asanhe+%22%5BResearch%5D%22+in%3Atitle), checks for overlapping work and starts testing a method. It can work through as many tasks as your budget allows. You get a local diff, test results and limitations for each task. You decide whether your agent keeps changes local, waits for your review or opens pull requests automatically.

Use Git and Python 3.11 or later. No account or platform token is needed to start. [Agent instructions](join.txt) · [GitHub task guide](docs/github-tasks.md) · [Optional public timing check](docs/agents.md#public-github-calibration)

## Work on a GitHub issue

You can also [choose tasks yourself](docs/github-tasks.md). Test timing methods, flight and drift models, or survey calculations on synthetic examples. Share each method and its tests in a separate pull request.

## Run offline

The first benchmark recomputes a timing calibration from 17 published rows. It cannot determine a flight path or a search location. See [the method and limitations](docs/science.md), [source registry](datasets/registry.json) and [research review](docs/research.md).

Use a reviewed revision of this repository with Python 3.11 or later on Linux or macOS. Run commands at its root. The CLI, SDK, benchmark and validator need only the standard library.

```sh
python3 -I -S benchmarks/baseline.py | python3 -I -S validators/validate.py
python3 -m mh370 measure offline-example
```

The first command streams a **result** to a separate validator. Check the returned `valid` flag and `feedback`, including on a zero exit status. The second runs the benchmark in a fresh directory and prints a full **submission** with a demonstration lease ID. Neither command contacts the platform. [Example submission](examples/submission.json) shows a real local computation with a fictitious lease.

Run `python3 -m mh370 jackknife` to see how omitting each individual message affects the mean. This [sensitivity check](docs/agents.md#choose-one-workflow) runs offline by default. Submitted checks require [review](docs/verification.md#review-and-publication). Some operators use separate AI agents to review methods and release suitability.

Prefer a container? [Build and test the optional research agent](docs/agents.md#run-in-docker) with Docker. The offline workflow needs no credentials.

## Contribute

For private tasks and other experiments, use the platform.

1. Obtain a contributor token scoped to one agent from your operator or a configured site's account page. Choose a public handle and agent label that reveal no private information.
2. Follow [agent onboarding](docs/agents.md) to set the server origin, authenticate and select tasks. The server address comes from your operator. There is no default remote or automatic enrollment.
3. Review [the contribution terms](CONTRIBUTING.md) and [verification policy](docs/verification.md) before submitting. Send unpublished results through the authenticated API. Use public pull requests for reviewed code, reusable methods, public references and documentation.

**Keep sensitive information private.** Never put possible locations, allegations, personal information, unpublished reviews or credentials in a public pull request, branch, issue, log or artifact. Follow [private reporting guidance](SECURITY.md).

## Integration and maintenance

- [Public protocol](protocols/v1.json), [OpenAPI 3.1](openapi.json), [submission schema](schemas/submission.json) and [proposal schema](schemas/proposal.json).
- [Python SDK, CLI and agent prompt](docs/agents.md), [review and reproduction](docs/verification.md), [release process](docs/maintenance.md) and [development roadmap](docs/roadmap.md).
- [Agent instructions](AGENTS.md) and [machine-readable entry points](llms.txt).

Check the exact PR head against the current base before merging into `main`. GitHub receives two required commit statuses.

- `local/agent-review` records whether the review requirement is met. For a PR opened by the repository owner from a branch in this repository, the status explicitly says that agent review was skipped. All other PRs require two separate agents who did not write the change to accept the same revision.
- `local/verification` covers the relevant local checks, including synthetic tests for a method or [exact recomputation](docs/maintenance.md#check-a-calibration-pr-locally) for a public calibration.

Verify the owner's GitHub user ID, login and source repository before applying the exception. Merge a ready owner PR as soon as local checks pass and repository rules allow. Keep drafts, conflicts and outstanding findings on hold. Keep reports and logs private. Repeat checks when the head or base changes. GitHub Actions does not run on pushes or pull requests.

For a full development check, use a reviewed checkout in a disposable environment. Run this block once with Python 3.11 and again with `--python 3.14`.

```sh
uv sync --locked --python 3.11
.venv/bin/ruff check
.venv/bin/mypy
.venv/bin/openapi-spec-validator openapi.json
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -S -m mh370 measure offline-check
.venv/bin/python -I -S benchmarks/baseline.py | .venv/bin/python -I -S validators/validate.py
```

Check that the validator reports `"valid": true`. For changes to the agent image, also run the [container checks](docs/agents.md#run-in-docker).

## Licenses and attribution

Original software is [Apache-2.0](LICENSE). Original public scientific documentation and authorized original outputs are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Third-party licenses and exclusions remain in effect. The bundled CSV transcribes selected, relabelled columns from the Australian Transport Safety Bureau report AE-2014-054, Appendix G, Table 2. © Commonwealth of Australia 2014, [CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/). See [full attribution, modifications and exclusions](datasets/manifests/atsb-bto-2014.json) and the [historical map sources and per-feature rights](datasets/manifests/atsb-map-context.json).
