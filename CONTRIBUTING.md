# Contributing

Thanks for considering a contribution.

## Before opening a pull request

1. Open an issue for substantial changes so the design can be discussed.
2. Keep changes focused and document new configuration options.
3. Do not include model weights, personal images, generated media, secrets or billing exports.
4. Confirm that any workflow, model or custom node you add is compatible with its stated license.
5. Add or update documentation for user-visible changes.

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

Run checks:

```bash
ruff check .
python -m compileall -q .
```

## Pull request checklist

- [ ] No secrets, tokens or private media included.
- [ ] Documentation updated.
- [ ] Configuration defaults are safe for local use.
- [ ] Errors are handled and messages are actionable.
- [ ] New dependencies are justified.
- [ ] Model/workflow license and compatibility notes are documented.

By submitting a contribution, you agree that it is provided under the repository's Apache-2.0 license unless a separate written agreement says otherwise.
