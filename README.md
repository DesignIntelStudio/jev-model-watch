# jev-model-watch

Once a week (Mondays 14:17 UTC, which is 08:17 CST or 09:17 CDT) a GitHub Action reads OpenRouter's public model list (https://openrouter.ai/api/v1/models, no key) and compares the TypeSafe Jev entries (ids, input and output price, context length) with `watch/pinned.json`.

The result is written to `watch/status.json`: `same`, `changed` (with what was added, removed or changed), `seeded` (first run fills `known`), or `fetch failed`.

It opens no issues and sends no messages. It holds no secrets: it uses only the workflow's own token, with permission to commit to this repo. `pinned.json` changes only on the first run or by hand.
