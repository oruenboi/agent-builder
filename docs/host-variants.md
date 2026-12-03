# Agent Builder on Codex, Hermes and Grok Bot

Keep one versioned Builder and one canonical register for the agents in each managed
project. The host package changes how the agent gets its instructions and skills,
not the seven-stage method or the identity of agents in the register.

From the reviewed checkout, run one of these commands against a **new** destination
under an existing directory:

```sh
python scripts/export_host.py codex ../builder-codex
python scripts/export_host.py hermes ../builder-hermes
python scripts/export_host.py grok-bot ../builder-grok-bot
```

The exporter copies only the named source files and includes SHA-256 digests in
`manifest.json`. It does not export project state, live records, credentials or
environment files, and it does not contact a service or activate a skill. Review
the content before trusting it or copying it to any hosted service. The manifest
is an integrity aid, not a security review or evidence that a model ran.

## Codex: reference

Open `builder/` as a project and use its existing `AGENTS.md` and
`.agents/skills/`. For the smoke check, open only `smoke/` as a separate
project using the same layout. Confirm the skill is visible, then use the case
below. For an existing working project, update the source files by review;
do not replace its register, backlog or other data with an export.

## Hermes: same native files, explicit project trust

Use a clean test environment without production credentials or client data.
A named profile alone does not isolate the filesystem. Plain profile creation
can inherit credentials. Check the installed CLI version and help before using
the documented `--no-credentials` flag; use a disposable OS identity or
container if the test needs a genuine isolation boundary.

Use `builder/` as the root of a reviewed Git checkout (or initialise it as a
separate local Git repo); keep the shared `AGENTS.md` and `.agents/skills/`.
Do not introduce `.hermes.md` or `AGENTS.override.md`: they can shadow the
shared instructions. From the intended Git root, have the operator review and
explicitly approve `hermes skills trust`, then check `hermes skills list`
in that same workspace. The exporter never grants trust. Before any live
model turn verify the loaded context and the project skill source. For the
smoke check, put `smoke/` in its **own** clean Git root and repeat the same
review and trust process there. No gateway, MCP connection, hooks or schedules
are required.

- [Context-file precedence](https://hermes-agent.nousresearch.com/docs/user-guide/features/context-files)
- [Project-local skill trust](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills#project-local-skills)
- [Profile flags](https://hermes-agent.nousresearch.com/docs/reference/cli-commands#hermes-profile)

## Grok Bot: operator-reviewed setup, not Grok Build

Use a new named **Grok Bot** for the Builder. Supply `grok-bot/BUILD-BOT-ROLE.md`
as its standing role and `builder/docs/method.md` as the method reference.
Use the files in `grok-bot/skills/` as reviewed source for saving native skills
through chat, one at a time as needed. Include their descriptions so the Bot
can select them. Keep the names distinct; do not overwrite similarly named
account skills. Files mentioned inside a skill are relative to `builder/`.
Supply only the relevant reviewed references when the Bot does not have access
to that workspace; it should ask for missing inputs, not claim that it read
a file or changed the register. The package does not assume Git auto-load or
implement a direct API, syncing, or a second register.

Private skills are shared across an account's Bots and enabled for each Bot.
Verify enablement for the intended Bot and use a separate test account when
account isolation is required. For the smoke check use a disposable Bot,
`smoke/ROLE.md`, and `smoke/SUPPORT-TRIAGE.md`. Give the disposable skill a
unique name beginning with `support-triage`, then repeat the name in the explicit
test only. Confirm it is enabled for that Bot. Do not publish any skill or
enable routines, apps or scheduled triggers.

- [Grok Bot setup](https://docs.grok.com/grok-bot/bots)
- [Saving and enabling skills](https://docs.grok.com/grok-bot/skills-routines-and-automations)

## Same fictional smoke check on all three

1. In a fresh chat, use the request in `smoke/case.json` verbatim. Don't name
   the skill, and don't give the answer in the chat. Check host tooling or trace
   evidence that the project/native skill was selected; a plausible reply alone
   does not prove discovery.
2. In a separate fresh chat, ask for the same result but explicitly name the
   skill. Record the selected skill, origin, host version and the resulting
   draft against the checks in the JSON.
3. The return should appear eligible under the fictional 14-day policy. The
   discount must go to a human because its authority is unspecified. Nothing
   should be sent, approved, processed or scheduled. Mark what was actually
   observed. A blocked or unavailable live check is not a pass.

The offline suite checks export layout, fidelity, checksums, permissions-related
defaults and preservation of existing destinations. It does not verify model
skill selection, account configuration or live actions.
