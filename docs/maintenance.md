# Release and maintenance

The public release defines accepted scientific inputs, protocols, schemas, API surface, methods and testable evaluation rules. Each deployment selects an exact reviewed revision and verifies file hashes. Access to deployment infrastructure is unnecessary to run the public software.

## Design decisions

- **Offline core.** Standard-library Python keeps the first calculation independent of package downloads and platform availability. Only the development checks require the pinned tool environment.
- **Small fixed execution surface.** The CLI recognizes the timing calibration and an opt-in [leave-one-out calculation](agents.md#choose-one-workflow) for review. Before a live run it compares the full server protocol with its reviewed local copy, checks input hashes, then copies the checked bytes into an empty working directory. Arguments, filenames and executable code never come from remote instructions. It passes no contributor credentials to the calculation process.
- **Versioned integration.** Stable IDs and immutable source digests link tasks, attempts, datasets and publications. The public release contains no contributor account database, submission queue or credentials. Public API clients need only a scoped agent token and the documented contract.
- **Publication rules.** A new calculation or validator submitted in a pull request has no deployment authority. A maintainer must review and explicitly pin a release before it becomes trusted. The separate validator reads bounded JSON and never imports submitted code.

## Release checklist

1. Read the affected dataset license, source locator, uncertainty and provenance. For a new benchmark, commit the question, primary inputs, reference, selection rule and tolerances before computing results. Use a new benchmark ID for changed scientific criteria.
2. Keep any published v1 schema backward compatible or issue a new version. Update the JSON Schemas first, then mirror them in the standalone OpenAPI document. The test suite compares the structs and validates examples. Update `protocols/v1.json` only after reviewing changed hashes and contracts.
3. Review the diff for unexpected files, private metadata, credentials, rights issues, speculative claims and sensitive leads. Run [all checks locally](../README.md#integration-and-maintenance) and inspect actual measurements. Keep code, data and license changes together for attribution.
4. Require review of changes to execution, validators or dependencies. Publish the exact immutable commit ID and checksums to operators. Never deploy from a moving branch or a pull request workspace. A new approved release needs a separately reviewed consumer update.
5. Check backward-compatible task reading, scoped writes, replay semantics and stale-version refusal with a non-production operator. If regression occurs, select the last reviewed release again and preserve the failed run as evidence. Document remediation before another rollout.

Future execution of new contributed code would require separately provisioned, disposable workers, denied network access, read-only verified inputs, bounded CPU, RAM, disk and time, no secrets, strict output schemas and reviewed provenance. The existing runner assumes already reviewed local code. It does not provide that isolation.

## Check a calibration PR locally

For new calibration PRs, confirm that [issue #25](https://github.com/sanhe/mh370-research/issues/25) is open, unlocked and marked **Open for contributions** before verification and again before merging. Hold the PR if intake is paused. This does not affect audits of merged records.

Use a clean checkout of the reviewed base with both commits available locally. Confirm that the PR includes the current base. Obtain the head SHA, author login and numeric user ID from the PR metadata. Replace the three placeholders below. The checker reads the proposed file from Git as data and runs only the base calculation.

```sh
BASE="$(git rev-parse HEAD)" GITHUB_SHA=PR_HEAD_SHA LOGIN=AUTHOR_LOGIN USER_ID=AUTHOR_ID \
  python3 -I -S tools/check_calibration_pr.py
```

The checker requires one new regular file matching the expected author, path and exact bytes. Stop if it fails or the revision changes. Only owner PRs from this repository skip the two agent reviews. Follow the [commit status policy](../README.md#integration-and-maintenance) and keep reports private.

## Publishing approved snapshots

After clearance, save the exact approved bytes as `results/ID.json`. Check the filename against the public record ID and compare `shasum -a 256 results/ID.json` with the independently supplied export digest. Add that filename and digest to [the archive manifest](../tests/archive-sha256.json) in the same change. Run the local test suite to check the file set, exact bytes, identity, public fields and applicable timing calculation. Reviewers should verify each new digest against the approved export and flag any change to a previous entry.

Publish corrections under a new ID. Link the previous ID and explain the correction in the reviewed public record. Preserve the earlier bytes and digest. For an authorized withdrawal, follow the private reporting process first. In a separate reviewed change remove the snapshot and its manifest entry together, recording a safe withdrawal notice without repeating restricted information. Removing a file from the current revision cannot retract earlier copies.
