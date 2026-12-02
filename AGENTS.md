# Engineering rules

- Write all new source code, identifiers, filenames, technical comments, docstrings and tests in English.
- Keep existing public interfaces, persisted JSON keys, MCP tool names and user-facing translations compatible. Do not rename them without a migration plan.
- Domain code must not depend on infrastructure or presentation. Inject dependencies into application services; wire concrete adapters at composition roots.
- Run `python tools/check_architecture.py` for architecture changes. Remove exact legacy exceptions when their dependency is eliminated; do not add exceptions to bypass a new violation. See `docs/ARQUITECTURA.md`.
- Run `python tools/run_tests.py` for the shared local/CI suite; new test scripts are discovered recursively.
- Add regression tests for changed behavior. Run existing tests and Windows/Linux packaging checks before merging.
- Never commit secrets or user data. Do not merge or publish releases without maintainer approval.
