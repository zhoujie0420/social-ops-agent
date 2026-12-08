# Contributing to `social-ops-agent`

Thank you for helping improve `social-ops-agent`!

## Architectural Guardrails
1. **Zero Personal Data in Git**: Never commit handles, webhooks, API keys, local macOS/Linux home paths, or live `runtime/` artifacts. Always run `python3 core/agent_cli.py check-secrets` before opening a PR.
2. **Zero-Ban-Risk Execution**: Do not introduce headless cookie-stealing or unofficial API posting bots (e.g., fragile third-party X/XHS write MCPs). Platform execution stays on persistent local browser profiles (`ego-browser`), Read-Only Radar, or official CLIs (`douyin-open-cli`).
3. **Zero Core Python Dependencies**: Keep `core/`, `web/`, and `tests/` runnable on Python 3.11+ standard library alone so users can run `./start.sh` with zero `pip install` friction.
4. **Clean-Git Remotion Rendering**: Video/card scripts must pass dynamic data via `--props` and temporary files inside `runtime/`, never overwriting tracked `platforms/douyin/video-engine/src/data/*.json`.

## Local Development Check
Run the single-command maintenance check before committing:
```bash
python3 core/agent_cli.py maintain
```
All CI checks (`py_compile`, `unittest`, `check-secrets`, JSON schema validation, `tsc --noEmit`) must pass.
