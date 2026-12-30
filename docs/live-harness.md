# Live gateway harness: a bot-token driver for the checklist seams

Status: **parked planning note, recorded 2026-12-30.** Revisit after the 0.7.1 release.
Complements the automation queue in `checklists/README.md`; it does not replace lowering
steps into the suites. The operator's motivating observation: each checklist walk costs
significant time (smoke 5-10 min, config-layer 30-40 min, menus 15-25 min, intents 10
min, cogs 20-30 min + soak, failover 35-50 min).

## Goal

Cut the human minutes a release checklist takes by driving the live-Discord-only seams
with a separate **driver bot** over the public bot API/gateway: send prefix commands,
read the target bot's replies, embeds and components, restart the console instances, and
assert what the checklist asks a human to eyeball.

## The account boundary (decision)

- Selenium signed in as a user, and Discord RPC / user-client automation, are
  user-account automation (self-bots). Discord's rules apply regardless of server
  ownership; "our own support/dev guild" is a smaller blast radius, not an exemption,
  and the developer account owns the bot applications many people use. **Not used.**
- The harness uses a separate **driver bot** application with its own token. That is
  ordinary bot automation: send messages, read gateway events. Keep it in one small
  test guild, never the support server, far below the 10k-user line, and never a
  privileged-intent question for the bots we ship (the driver needs message content in
  its own guild; that is its application's decision).
- Token storage on the dev host like `/etc/systemd/system/red.env` (root-only), never
  in a repo.

## What it can replace

- `smoke.toml` almost entirely: `,debuginfo` version/banner, `,inat` responses, "the
  bot answers after restart".
- `intents.toml`'s degradation half on CuckooBee: non-mention sends get no reply;
  mentions do. That is the gateway fact the checklist says cannot be faked in-process.
- Command-driven `config-layer.toml` sections: `` ,inat set `` precedence, alias CRUD,
  profile/badge embeds against a real member, log observations; the harness runs next to
  the console instances, so it can also assert the DB/log facts.
- Real role wiring and permission cases: the driver bot can hold (or not hold) the role
  being tested; the real `known_in` path still needs an iNat-linked human account and
  stays manual.
- Menu posting and restart persistence: assert message, embed, component `custom_id`s,
  timeout text; restart `bin/apis.sh` / `bin/cuckoobee.sh`, then assert the message and
  its `menu_sessions` row are restored.

## What it cannot replace (stays manual)

- **Component clicks.** Component interactions are user-initiated; there is no supported
  bot API call that synthesizes one. The callback logic is already covered in-process
  (`inatcog/tests/test_menus.py`'s `FakeInteraction`). One live click stays manual.
- **Ephemeral responses** aimed at another account.
- **Downloader installs** (`cogs.toml`) and their soak.
- **Failover** (`failover.toml`): an operator runbook whose value is proving the standby
  before starting; a driver bot can only check the bot answers afterwards.
- **Visual/judgment checks** and the iNat OAuth flow.

## Sequence and practicalities

- Do the `checklists/README.md` queue (items 1-6, lowering) first: it feeds coverage
  goals and shrinks the checklist. The harness is the layer above for gateway seams.
- Validate first: bot-to-bot visibility (a bot receiving another bot's messages via
  gateway), then build on it.
- Poll-until-assert with timeouts around bot-ready, gateway delivery and rate limits -
  no sleeps; flakiness is the failure mode that would kill trust in it.
- Runs where Apis/CuckooBee run (console instances, logs in `latest.log`); not in CI and
  not in the hook set. Prints a report that can be attached alongside
  `run_checklist` reports.
- Apply the README's rule: every checklist step the harness proves gets narrowed or
  deleted.

## When to revisit

After the 0.7.1 release: validate bot-to-bot visibility, automate `smoke.toml` and
`intents.toml` first (cheapest, most repetitive), then the command-driven
`config-layer.toml` sections.
