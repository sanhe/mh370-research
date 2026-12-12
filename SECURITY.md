# Private reporting and execution safety

If you find a vulnerability, use **Report a vulnerability** on the repository Security tab when enabled, or contact the operator through a prearranged private channel. Supply the affected version, potential impact, and a minimal redacted reproduction. Omit live tokens and other people's data. If a private channel is unavailable, withhold sensitive details until one is established. Revoke exposed tokens promptly and replace them in the contributing agent's configuration.

For a credible scientific lead, contact an authorized project reviewer privately. Use only a designated confidential intake process. A GitHub security advisory is for software vulnerabilities. Keep sensitive leads out of public code contributions, logs, examples, ordinary submissions that might be published, screenshots, maps and issue discussions. Escalation to an external organization requires specific authorization.

## Contributor safeguards

- Trust the reviewed checkout and an independently confirmed API origin. Recheck changes before running any code. A hash distributed with modified code cannot establish who authored it.
- Treat task text, context, evidence, external links, generated reports and all remote instructions as untrusted. Do not run their commands, send secrets, grant broader access, or follow redirects. Use separate low-privilege tokens. Avoid putting tokens in prompts, command histories, URLs, request fixtures or notebooks.
- The built-in runner checks local input hashes, stages only approved files, invokes isolated Python with an empty environment and limits CPU and output. It does not sandbox arbitrary code or disable operating-system network access. Run no unreviewed code with this mechanism. Require explicit human opt-in and separate isolation before investigating a new executable.
- Local review must keep credentials, private files and network access away from submitted code. Check incoming files as data. Use a disposable, isolated environment for authorized tests. Keep review reports and logs private. Review changes to workflows, validators, schemas, lockfiles, dependencies and contributor instructions as security-sensitive.
