# Project instructions

## Commit attribution

- The user explicitly prohibits Claude/Anthropic co-author credits in this project.
- Never add a `Co-Authored-By` trailer naming Claude or Anthropic.
- Do not add AI co-author trailers unless the user explicitly requests them.
- Keep the user's configured Git author and committer identity.
- Enable the repository guard with `git config --local core.hooksPath .githooks`.
- Do not bypass the commit-message guard.

## Existing work

Preserve existing project files and execution evidence. Keep environments, caches,
credentials, and downloaded large artifacts out of version control.
