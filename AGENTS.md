# Instructions for AI assistants

Claude and ChatGPT develop this project together for its owner. **GitHub is the single source of truth.** A ZIP or a chat is never newer than the repository unless the owner says so.

## Before each session
1. Pull the latest changes.
2. Read this file, `docs/HANDOFF.md`, `docs/ROADMAP.md` and `docs/CHANGELOG.md`.
3. Check open branches, issues and pull requests.
4. Create a dedicated branch from `main`, such as `claude/<topic>`, `chatgpt/<topic>` or `release/<version>`.

## Rules
- Never overwrite another assistant's work. Never force-push. Never commit directly to `main`.
- Merge into `main` only verified changes, and only when the owner has authorized it.
- **Merging a higher `VERSION` into `main` ships it to every user** at their next start. Leave `VERSION` alone until the change is tested.
- Do not add unrelated features or redesign the app without a request.
- Code, documentation, interface and commit messages are in English. Amounts stay in euro. New York is the default time zone.
- The app must suit any person and portfolio, not only the owner's.
- Updates add to user preferences and never reset choices. Any exception needs the owner's agreement and a changelog entry.
- The Customize button stays visible at the top left.
- Do not change the repository visibility.

## Never commit
Portfolio data, `seed.json`, databases, `phone.json`, `welcome.json`, logs, credentials, API keys, tokens or private configuration. Check `git status` and the diff before each commit. If something private is pushed, tell the owner at once.

## Features to preserve
Yahoo streaming, priority commodity funds and US index ETFs, optional delayed futures, quote age, portfolio management, customizable interface, startup animations, phone access and automatic updates.

## Test before merging
- `python -m py_compile *.py desk/*.py windows/*.py` and `node --check static/app.js`.
- `python -m unittest discover tests`, with the libraries of `requirements.txt` installed.
- Start `server.py` with a temporary `DESK_DATA` folder and another `DESK_PORT`. Never test on the owner's real data.
- Open every page at desktop and phone width, and look for script errors and failed requests.
- Check that prices stream, and that preferences, watchlist and positions from the previous version survive.
- If `updater.py`, the launchers or the file list changed, test an update from the previous version, a broken build and the rollback.
- Say plainly what was not tested, especially on Windows.

Keep the `.bat` files with CRLF line endings. `.gitattributes` turns off conversion.
`requirements.txt` and `app-requirements.txt` are locked for Windows with hashes: regenerate them with `uv pip compile`, do not edit them by hand.

## Release
1. Update `VERSION` and `docs/CHANGELOG.md` on the branch, test, open a pull request and merge when authorized.
2. Tag the merge commit `v<version>` and create a GitHub Release.
3. Attach `DeskTerminal-<version>-Windows.zip`: the tracked files, without those starting with a dot, inside one `Desk Terminal` folder.
   Claude sessions cannot create releases: they prepare the package and the owner, or ChatGPT if it can, publishes it.
4. Check that the previous version updates itself from GitHub.

## After each session
Update the relevant documents and `docs/HANDOFF.md`, commit, push, and report the version and commit hash.
