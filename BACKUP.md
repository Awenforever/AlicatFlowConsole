# Remote backups

## Continuous mirror

- `git push backup main` mirrors every round to the private repository;
- each milestone also pushes a round-scoped tag (e.g. `milestone-*-r95-2026-12-01`).
- Latest round: `fd8384bf3127` (milestone-diagnostics-refresh-r95-2026-12-01)

## Full private history

- https://github.com/Awenforever/AlicatFlowConsole-backup
- Release `backup-2026-12-01`
- Asset `alicat-flow-console-full.bundle` (130,067,186 bytes)
- SHA-256 `d144dc699d0167feabdd48cc9b2110470a9b6df9b9fb16da99afc9188edeed0c`

Restore with:

    git clone alicat-flow-console-full.bundle alicat-flow-console
    cd alicat-flow-console
    git remote set-url origin https://github.com/Awenforever/AlicatFlowConsole-backup.git

## Public sanitized source

- https://github.com/Awenforever/AlicatFlowConsole
- Public source tree at `main` (126 files, commit `15d38faf456e59a7f46217945fc715e2bbd8afb6`)
- Sanitized archive: release `public-source-2026-12-01`, SHA-256 `07d65b1212a47c5cc253f306b11cf80fd0b36035390b3cbff0af2f96225e899d`
- Internal rig docs, `config.rig.json`, serial numbers and build artifacts are excluded.

This working checkout could not use `git push` to GitHub because the network reset HTTPS Git connections; the tree and assets above were created through the GitHub API and verified with `gh api`.
