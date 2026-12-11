# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 1.x (latest release tag) | ✅ Security fixes on `main`, released as patch tags |
| Older releases | ❌ Upgrade to latest `v1.x` |

## Reporting a vulnerability

Please report suspected vulnerabilities **privately** via GitHub Private
Vulnerability Reporting on this repository (Security → Report a vulnerability),
not as a public issue. Include: affected component, reproduction steps,
impact, and suggested fix if known. We aim to acknowledge within 7 days.

## Security model (read before deploying)

- **The dashboard is a local, single-user tool with no authentication.**
  `weft-dashboard/server.py` binds locally for one engineer. Do **not** expose
  it to a network: anyone who can reach it can trigger agent runs. Run it on
  localhost / a VPN / SSH tunnel only.
- **Agent execution is sandboxed.** Autonomous runs execute only allowlisted
  commands from `project.yaml`, only in `runs/<mission>/workspace` copies,
  with timeouts and budgets (`tool_adapters/base.py` SandboxRunner).
  Original/golden design files are never written by agents.
- **No credentials in the repo.** Tool licenses, tokens and proprietary design
  data must stay in your environment/`project.yaml` paths — never commit them.
  `.gitignore` covers runtime outputs; review `git status` before pushing.
- **Deterministic, offline analysis.** Agents make no network calls and use no
  LLM APIs; proprietary reports stay on your machine.
