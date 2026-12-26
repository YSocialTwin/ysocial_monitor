# Privacy and reporting

Run with a dedicated unprivileged user and trusted profile files. The monitor does not need application passwords, API keys, SSH keys, certificates or privileged access. It opens no listening socket unless you start `serve`. The optional Ollama and web probes are the only HTTP requests it issues.

`serve` is a read-only API protected by per-device tokens, stored as SHA-256 hashes. Optional password login (`api_login`, HTTPS only) checks YSocial hashes and limits each account to the experiments it may see. Bind it to a VPN address, never expose it to the Internet, and enable TLS if others share that network. It returns experiment, client and model names; see [docs/api.md](docs/api.md).

The private cache includes experiment names, relative database references, model names, PID observations and optionally scheduler messages and process names. Logs from upstream applications may contain secrets. Keep logs disabled unless needed. Turning a probe off does not sanitize old backups or discarded SQLite pages.

Keep configuration and state outside the checkout. The repository ignore list is a convenience, not a way to remove tracked secrets. Review staged files and Git author metadata before pushing. Never attach a real dashboard, profile, environment dump, terminal recording or database to an issue. Use the synthetic test fixture to reproduce problems.

For a suspected vulnerability, use a private reporting channel provided by the repository owner when available. Do not post sensitive details publicly.

## Operations commands
The installer installs commands capable of stopping jobs and moving or deleting data.
Use one dedicated account per checkout. Treat its executable files and configuration as trusted code.
Never grant passwordless administrative rights to user-writable scripts. The native stop uses
interactive local HTTP authentication with listener and connected socket checks. Use only a
trusted local machine. Never store a password in TOML. Inspect the selected group before confirming.
Keep the archive, retired copies and dashboard backups private. They can contain credentials.
