# GitHub webhooks: reporting project changes to #github-updates

Status: aligned 2026-12-30 across every Dronefly Project repository and the
`Red-DiscordBot` fork. A doc lives in the repo that owns the thing it describes; this one
is operations for the project's GitHub organization (`dronefly-garden`).

## What posts to #github-updates

Two independent things post to `#github-updates` in the Dronefly support server (guild
`615263302485803019`, channel `666682732969066526`):

1. **One GitHub repository webhook per repository**, pointing at Discord's
   GitHub-compatible webhook endpoint - the channel's `Github` webhook (id
   `665888628488142848`) with `/github` appended. This document configures these.
2. **Read the Docs build notifications**, configured in the Read the Docs project
   (`dronefly`, id `333820`) notification settings, not in GitHub. RTD posts
   `Build logs` embeds (`build:passed` / `build:failed`) through a separate Discord
   webhook in the channel; no repository webhook reproduces them.

The Read the Docs **trigger** webhooks on GitHub (section below) only start builds. They
do not post to Discord.

## The canonical Discord webhook

Every repository owned by the project (the table below) has exactly one webhook:

- name `web`, active, `application/json`, `insecure_ssl` `0`
- payload URL `https://discord.com/api/webhooks/665888628488142848/<token>/github`

The `<token>` is a secret. It lives only in GitHub's webhook configuration; never commit
it here or paste the full URL into an issue. `discordapp.com` redirects to `discord.com`;
the canonical host is `discord.com` (the `dronefly` and `dronefly-bots` hooks still used
the old host until 2026-12-30).

The events are identical on every repository:

- `push` - commits
- `create`, `delete` - branches and tags (release tags included)
- `commit_comment` - comments on commits
- `issues`, `issue_comment` - issues and comments on issues and pull requests
- `pull_request`, `pull_request_review`, `pull_request_review_comment` - pull requests
  and reviews
- `release` - GitHub Releases (none today; release tags produce `create`)
- `check_suite` - workflow results, one message per workflow run

### Why this event list

- **Only events Discord renders.** Discord's GitHub-compatible endpoint documents its
  supported set as `commit_comment`, `create`, `delete`, `fork`, `issue_comment`,
  `issues`, `member`, `public`, `pull_request`, `pull_request_review`,
  `pull_request_review_comment`, `push`, `release`, `watch`, `check_run`, `check_suite`,
  `discussion`, `discussion_comment`. The old main-repo list (from 2020) also selected
  `gollum`, `milestone` and `project_card`, which Discord silently ignores; they were
  dropped.
- **`check_suite`, not `check_run`.** Discord renders both, but `check_run` fires per
  matrix job: 4-5 messages per push on our 3.11-3.14 matrices (13 on the Red fork). That
  filled more than half the channel and hit the webhook's 30 requests/minute limit -
  GitHub deliveries were returning `429` and other notifications were lost.
  `check_suite` reports the same pass/fail once per workflow run.
- **No social or unused events.** `fork`, `member`, `public` and `watch` are social
  noise (our repositories are public already); `discussion`/`discussion_comment` never
  fire (discussions are disabled everywhere).
- **No "send me everything" (`*`).** `dronefly-miner` and `dronefly-bots` still used `*`
  before 2026-12-30; it also delivered unsupported events (`workflow_job`,
  `workflow_run`, `dependabot_alert`, `repository_vulnerability_alert`, ...), which never
  rendered and caused rate limits.

## Repositories

| repository | Discord hook | RTD trigger hook |
|---|---|---|
| `dronefly` | yes (`174424473`) | yes (`690696145`) |
| `dronefly-core` | yes (`395007718`) | - |
| `dronefly-discord` | yes (`411070017`) | - |
| `dronefly-cli` | yes (`731759558`) | - |
| `dronefly-miner` | yes (`676636588`) | - |
| `dronefly-doc` | yes (`690704616`) | yes (`690696295`) |
| `dronefly-bots` | yes (`347004489`) | - |
| `dronefly-monorepo` | yes (`731759571`) | - |
| `bombus` | yes (`731759574`) | - |
| `FrigateBird` | yes (`731759579`) | - |
| `.github` | yes (`731759581`) | - |
| `Red-DiscordBot` (fork, `dronefly/3.5`) | yes (`731759585`) | - |

No hook: `pyinaturalist-convert` is a fork of someone else's project, not a Dronefly
repository.

## Read the Docs trigger webhooks

The RTD project is connected to `dronefly-doc`, and the docs autodoc `inatcog` and
`ebirdcog` from `dronefly`. Only those two repositories feed a build, so only they carry
RTD's incoming webhook:

- URL `https://app.readthedocs.org/api/v2/webhook/dronefly/333820/` with RTD's webhook
  secret in the hook's `config.secret` (not readable from GitHub once saved)
- events: `create`, `delete`, `pull_request`, `push` - RTD's default set (it handles
  `create`/`delete` for version sync and `pull_request` for pull-request builds)

`dronefly-doc` had only `push` until 2026-12-30; both hooks now match RTD's default. Do
not add RTD hooks to the other repositories: their docstrings are not published, they are
only cloned into the build for imports.

A `406` response in an RTD hook's deliveries means RTD has disabled the project's builds
(RTD does this after repeated failures - it is what took the site down 2026-12-27 to
2026-12-29). Re-enable the project in the RTD project settings, not by editing the hook;
a `POST .../pings` on the hook returns `200` once it is active again.

## Checking and changing

```bash
# list a repository's hooks (mask the token before pasting the output anywhere)
gh api repos/dronefly-garden/dronefly/hooks --jq '.[] | {id, events, url: .config.url}'

# change a hook's events without touching its URL or secret
gh api -X PATCH repos/dronefly-garden/dronefly-doc/hooks/690696295 --input - <<'JSON'
{"events": ["create", "delete", "pull_request", "push"]}
JSON
```

To create the Discord hook on a new repository, `POST` the payload URL above (webhook id
+ token + `/github`), `content_type` `json`, `insecure_ssl` `0`, with the canonical event
list. When a hook's URL has to change, PATCH `config.url` with the full URL including the
token - or edit it in the GitHub webhook settings UI.

