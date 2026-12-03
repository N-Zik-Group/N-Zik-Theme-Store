# AGENTS.md — N-Zik Theme Store

**Version:** 1.2.0 | **Last updated:** 2026-12-03

Read [the catalog rules](rules/CODE.md), [the workflow rules](rules/WORKFLOW.md), and [the validation rules](rules/BUILD.md) before changing this repository. Match the maintainer’s language in conversation and use English for repository documentation and commit messages.

- `catalog/themes/` holds the catalog index and published theme revisions.
- `catalog/creators/` holds profiles, verified creators and the contribution blocklist.
- `catalog/schemas/v*/` holds versioned portable formats. V3 is the current writable format. The V1 and V2 catalogs and schemas remain available for compatible clients.
- `demo/` holds example packages and public demo assets. Android code is in the separate N-Zik repository.
- `.github/workflows/` and `.github/scripts/` hold the GitHub automation.

Follow the scope the maintainer authorized. Verify your changes and report the commit, test result and any remaining checks when you finish.

## BMad and shared workspace

See [BMad setup](rules/BMAD.md), [coding environments](rules/BMAD-TOOLS.md), [security](rules/SECURITY.md), and [recovery](rules/RECOVERY.md).

- This catalog is one repository in the shared N-Zik workspace, alongside the Android, desktop and website repositories. Run catalog validation and Git commands from this repository.
- Discover the nearest `_bmad/` by walking up from the working directory. In the standard layout, the shared BMad root is the enclosing workspace once initialized. Linked worktrees can use the main checkout or a configured `bmad.workspace` link. Do not create a separate installation merely because the active repository or IDE changed.
- Discover skills from the active tool's available skills and read the selected `SKILL.md`. Use `bmad` for setup, repair and routing; `bmad-build` for an implementation handed over end to end; `bmad-agent-architect` for format/API architecture; and `bmad-agent-ux-designer` for design work. Use `bmad-code-review` when a code review is requested. Follow each installed skill's entry point and rendered workflow rather than copying an older workflow or invoking its internal sources directly.
- Keep shared project settings separate from personal tool settings. BMad supports per-tool model and capability profiles; configuring Codex does not configure OpenCode or Antigravity. Use `bmad setup` in the active tool to inspect or configure its profile. Do not assume another tool's models, integrations or subagent support are available.
- Preserve the catalog compatibility, validation and publishing rules below. Documentation-only maintenance can proceed directly within the authorized scope; it does not require the application implementation workflow. Show the resulting diff and checks, and obtain approval before committing or pushing unless the user already authorized that action.
- Keep BMad-generated internals out of manual edits. Use `bmad setup` for runtime maintenance and `bmad-customize` for BMad overrides. Read shared planning paths from the resolved configuration; do not assume artifacts live inside this catalog repository.

## Appearance format changes

- When adding or removing a portable app setting, update the current schema (V3), Android's typed exporter/importer, preview reader and matching validation tests together. Preserve the earlier schemas for compatible clients.
- Compatible optional additions may extend the current format. Require a feature-specific minimum Android version when an older APK cannot understand the new field or enum value; keep that separate from the schema's minimum version.
- Removing a setting from the UI stops new exports of it; keep legacy fields recognized for existing documents. Removing or renaming a format field, changing its type or breaking its meaning requires a new schema version while preserving older readers and downloads.
- Android exports the latest schema implemented by that APK. Never switch exports automatically to a newer remote schema or silently discard unknown future fields. Unsupported imports and publication requirements must produce a clear error.
- Local export/import must not depend on server availability. Coordinate schema/validator deployment and Android support before enabling online publication of new features; never advertise compatibility with an APK that lacks them.
