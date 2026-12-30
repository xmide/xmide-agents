# xmide-agents

The plugin of xmide that knows the coding agents there are: Claude Agent, Codex, OpenCode, Qwen
Code and some forty more. For each it says the command that starts it, how to get that command,
and its icon. xmide does the rest: it finds the ones that are installed, starts them and speaks
the [Agent Client Protocol](https://agentclientprotocol.com) to them. GitHub Copilot is in a
plugin of its own, xmide-copilot.

It has no code, brings no agent and installs none: an agent is a program that the user has or
gets, with its own licence, account and terms.

## Install

It needs an xmide built from `ide/` at 4192d1d (2026-12-30) or later. One from before does not know
the key `terminal-resume` of an agent: it refuses the whole plugin and names what it does not know, so
install the new xmide first and then the plugin. The manifest cannot say this: it only has the
version of the plugin API, which is 0.1 in both.

In xmide, run **Plugins: Install from Folder...** from the command palette and choose this
folder. After a change, install it again. xmide asks whether the plugin may run programs: an
agent is one.

While working on it, xmide can load the plugin from here instead. From `ide/`, this takes
every plugin whose repository is beside it, and **Plugins: Reload Plugins** takes a change:

```sh
XMIDE_PLUGINS_DIR=.. cargo run
```

## What is in it

- `xmide-plugin.toml`: the manifest, with all the agents. It is written by the script.
- `catalog.toml`: what we say of each agent, and the agents that are left out, with the reason.
- `registry.json`: what the public [registry](https://github.com/agentclientprotocol/registry) of
  the protocol says of each agent, reduced to what is used and without versions.
- `update.py`: joins the two and writes the manifest. `test_update.py`: its tests.
- `icons/`, `ICONS.md` and `LICENSES`: the icons, what the terms of each are, and their licences.
- `check/`: loads the plugin with the code of xmide, to see that it takes it, and has that read and
  make a subagent of each agent in the form its maker shows, in a folder of the test, and say which
  files with instructions each takes. It takes the folders and who wins from the manifest:
  `test_update.py` has those, written by hand.

## Bringing it up to date

```sh
./update.py          # needs Python 3.11 or later
git diff             # what the registry changed: to be read before it is committed
./test_update.py
(cd check && cargo test)    # needs ide/ beside this folder
```

Running it again when nothing has changed changes nothing. `./update.py --offline` writes the
manifest from the `registry.json` that is here, after a change in `catalog.toml`.

**Read the diff as commands that somebody will run: that is the real check.** The registry is
written by others. The script takes only names, packages, arguments and variables of a few plain
forms, and refuses the ones it knows to switch off the questions of an agent, to change which
code runs or to hold a secret. That is a list of known cases, and there are others. So arguments of the
registry other than `acp`, `--acp` or none stop it too, and so does any variable, until `catalog.toml` has
them in `registry-args` or `registry-env` with the reason, or others in `args` or `env`. It says which
agents have another command, which now have an interface that is another program than their
command, and which have their subagents in another folder, where xmide reads and writes, and
writes nothing if something is wrong. It cannot know whether a
package is the right one: look at whose it is when a name changes. An agent that is new in the
registry stops the script until `catalog.toml` says something of it.

## The rules of the list

- A command is one that is installed. Nothing is started with `npx` or `uvx`, which would get
  a package from the network without asking.
- An install line is one command of npm, bun, uv or cargo, the same on every system. An agent
  whose maker only has a script for each system, Homebrew or an archive has none, and the
  manifest says so beside it.
- fast-agent is started with `--no-shell` in place of `-x`, which the registry has and which gives the model a
  shell and the files. Its maker's page says that tool calls ask first over the protocol, but in its source its
  own shell and files do not: `catalog.toml` names where. Without either, a skill in the folder of the project
  turns them on. So in xmide its model runs no commands and does not read or change files, also if the user's
  configuration of fast-agent has it, but by the MCP servers it has, which ask. If a new version asks before
  its own too, `-x` can be taken, with that as the reason.
- Claude is named Claude Agent, as Anthropic asks. Its adapter and that of Codex are told to run
  the command of the user, not the copy they bring.
- An agent's own interface, in a terminal, is its command alone. Where that is wrong, `terminal`
  says the right one, or that there is none. No argument of it switches off the questions of
  the agent, or gives it a tool that it would not have.
- `terminal-resume` has the arguments with which that interface goes on with a chat that was begun in
  xmide, with `{id}` where its id goes. An agent has it, or a reason in `no-terminal-resume`. Two things
  have to be read in the pages or the source of its maker: the arguments, and that the id of a session in
  the protocol is the one that they take. For an agent with an adapter that is in the source of the
  adapter: those of Claude, Codex and Pi hand on the id of the agent, and that of Amp has its own. None
  was tried. **A change is not noticed by the script**: look at what `catalog.toml` names beside the key
  when an agent or its adapter has a new version.
- `connector-sign-in` says whether an agent can sign in to the service of a connector that xmide gives it
  with a chat: `true` if the chat is enough, `false` if not, as when it can only do it in its own terminal
  or for the servers of its own list. Its maker says it or its source shows it, that of the adapter if it
  has one. Without it xmide says nothing, and `no-connector-sign-in` has the reason: that its pages have
  nothing of it is no `false`.
- Where an agent keeps its subagents, and how it writes them, is `roles`, all of it read in the
  pages or the source of its maker and nothing from the registry. An agent has it or a reason in
  `no-roles`: it has none, a manifest cannot say it, or not enough is known. Who wins when the user
  and a project have the same one is always said, never supposed.
- `empty-tools` says what an agent makes of a list of tools with nothing in it, `[]`: `"none"` of
  its own tools, or for some `"all"` of them. An agent has the word only if its maker says so of
  such a list, or its source shows it. Without it xmide says that it is not known, and a wrong
  `"none"` is worse than that.
- `session-option` is the id of the option by which a whole chat takes a role, read in the source of
  the adapter, or of the agent if it speaks the protocol itself. Its values have to be what `id` says
  that a role is known by. So far only Claude and OpenCode have it. **An id that changes is not noticed
  by the script**: the registry does not have it. xmide then says nothing of roles, or, if the id is now
  that of another option, takes the values of that for roles. So when one of the two has a new version,
  look at the files that `catalog.toml` names beside it.
- Which files with instructions an agent reads by itself is `instructions`, read as `roles` in the
  pages or the source of its maker. Only the names that it always looks for in the user's folder or
  that of the project are said, and only where the maker says which goes first. An agent that takes only
  the first that is there has `reads = "first"`, and all of them in their order. What more it reads,
  as in folders above, by an include or by its settings, is left out: xmide says that there may be
  more. A variable that moves a folder above that of the file cannot be said either: `catalog.toml`
  has it beside the table, and why Cursor has none. The agents without roles
  were not read for this, and need no reason.
- An agent has the generic icon unless `ICONS.md` says why it may have its own.
- Commands and install lines were read in the pages of the makers, but for a few that
  `catalog.toml` names. They were not run, but for OpenCode, which was started with its line and
  answered.
