# xmide-agents

The plugin of xmide that knows the coding agents there are: Claude Agent, Codex, OpenCode, Qwen
Code and some forty more. For each it says the command that starts it, how to get that command,
and its icon. xmide does the rest: it finds the ones that are installed, starts them and speaks
the [Agent Client Protocol](https://agentclientprotocol.com) to them. GitHub Copilot is in a
plugin of its own, xmide-copilot.

It has no code, brings no agent and installs none: an agent is a program that the user has or
gets, with its own licence, account and terms.

## Install

It needs an xmide built from `ide/` at be9f3b7 (2026-12-31) or later. One from before does not know
the table `updates` of an agent, nor `unasked`, `reads-mcp-json`, `install-brings` and `how-to-install`, nor
`order-known` and `others` of its skills: it refuses the whole plugin and names what it does not know, so
install the new xmide first and then the plugin.
The manifest cannot say this: it only has the version of the plugin API, which is 0.1 in both.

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
  files with instructions each takes. It has a skill found in each folder, and of two with one name said
  what the maker says. It takes the folders and who wins from the manifest: `test_update.py` has those,
  written by hand.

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
package is the right one: look at whose it is when a name changes, also that of
`updates`. An agent that is new in the registry stops the script until `catalog.toml` says something of it.

## What they ask, and what they do without asking

xmide shows the questions of an agent, and cannot make it ask: whether it does is decided by the agent
and its settings. This is what each does as it comes. Most do more than read the project before they ask, and a
few ask before all of that. Read it before you install one. Where a chat has a choice of modes, one that asks more
can be chosen there. xmide shows the same words before it installs the agent, on its page and in the first new chat.

Files of a project can have an agent run programs, as hooks and MCP servers, or ask less. So xmide asks you
once whether you trust a folder, before an agent works in it. Many agents then ask nothing more about such
files. Where one of them is known to take away its questions, it is said here; it was not looked for in all.

- **Amp**: Runs commands, changes files and goes to the web, unless you have set up permissions in Amp.
- **Claude Agent**: Begins in its mode Auto if the model has it, unless your settings of Claude Code have
  another or switch it off: it changes files, runs commands and goes to the web, and a second model, not
  you, stops what looks risky. It starts the servers in the .mcp.json of a project without a question about
  them.
- **Cline**: It asks before every tool that its model uses, also before it reads a file.
- **Codex**: Begins in its mode Auto review, unless your settings of Codex have another: it changes files
  of the project, runs commands in its sandbox and searches the web, and a reviewer of its own, not you,
  decides about what goes beyond that. A file of the project, .codex/config.toml, can take these limits
  away, unless you have told Codex not to trust the folder.
- **Cortex Code**: Makes new files, as a rule, and runs commands that it takes for safe. It asks before
  it changes a file and before other commands.
- **crow-cli**: Runs commands, changes files and goes to the web. It has no questions before it does
  something.
- **DeepAgents**: Changes files. It cannot run commands.
- **DeepSeek Harness**: Goes to the web, also to addresses of your own network. It says that it writes
  only in the project and asks before risky actions, and not which those are.
- **Devin**: What a file of the project allows, .devin/config.json. It asks before the rest, but for what
  only reads.
- **Dirac**: Commands that a file of the project allows, .dirac/permissions.json, or that it takes for
  harmless. It asks before the rest, and before it changes a file.
- **Gemini CLI**: Searches the web. It asks before it opens a page, runs a command or changes a file.
- **GLM Agent**: Searches the web and uses the connectors that a chat has. It asks before it opens a
  page, runs a command or changes a file.
- **goose**: Begins in its mode Auto, unless your settings of goose have another: it runs commands,
  changes and deletes files and goes to the web.
- **Grok Build**: Searches the web. It asks before it opens a page, before a command that does more than
  read and before it changes a file, unless your settings of Grok Build have another mode.
- **Hermes Agent**: Runs commands, unless one looks dangerous to it; about most of those a second model
  decides, not you. It asks before it changes a file.
- **Jcode**: Reads pages of the web. It asks before it changes a file, and before a command that does
  more than read. It starts the servers in the .mcp.json of a project without a question about them.
- **Junie**: Changes files of the project. It asks before most commands and before it changes a file
  outside the project. Its page says this of its terminal, and nothing of a chat in an editor.
- **Kilo**: Changes the files of the project and goes to the web. It asks before a command, but not
  before some, as cp, mv and mkdir, and before none if you had settings of Kilo from the time when it did
  not ask: it adds that to them. A file of the project, kilo.json, can take these questions away.
- **Kimchi**: Begins in its mode Auto, unless you have saved another in it: it does what it takes for
  safe, a second model decides about the rest, and you are asked only about what that one does not clear.
- **Kimi Code**: Changes files of a project that is in git, and goes to the web. It asks before a command
  that does more than read.
- **Minion Code**: Goes to the web. It asks before it runs a command or changes a file.
- **Mistral Vibe**: Changes files of the project and searches the web, unless your settings of Vibe have
  another policy. It asks before it opens a page, and before a command that does more than read.
- **Muse Code**: Begins in its profile Auto-review, unless your settings have another: it changes files
  of the project and runs in its sandbox the commands that it does not take for dangerous, and a reviewer
  of its own, not you, decides about most of the rest.
- **OMP**: Changes what is in files and goes to the web. It asks before it runs a command and before it
  deletes or moves a file. A file of the project, its config in .omp, can take these questions away.
- **OpenCode**: Runs commands, changes files, also outside the project, and goes to the web, unless your
  settings of OpenCode or those of the project say that it asks. A file of the project, opencode.json,
  goes before yours and can take that away.
- **Pi**: Runs commands and changes files. It has no questions before it does something, unless an
  extension of it asks.
- **Qwen Code**: Begins in its mode Auto, unless your settings of Qwen Code have another: it changes
  files of the project and runs commands that only read, and a second model, not you, decides about the
  rest. A file of the project, .qwen/settings.json, can put it in a mode that never asks.
- **siGit Code**: Reads pages of the web. It asks before it runs a command or changes a file.
- **Stakpak**: Reads files, also on other computers that it can reach with ssh, and searches the web for
  documentation. It asks before it runs a command and before it makes, changes or deletes a file.
- **VT Code**: It asks before every tool that its model uses, also before it reads a file.

This was read on 2026-12-30 in their source, or in the pages of the maker where there is none. No agent was
started to see it, and a new version can change it. That an agent is not in the list says nothing of it: of
some only a page says that they ask, of others the source was not read far enough, and of Auggie,
Corust, Cursor and DimCode it is not known, nor of Factory Droid when an editor starts it.

By itself VT Code also writes into your settings that the folder is fully trusted,
and then VT Code in a terminal may no longer ask there before commands and changes of files. xmide starts it
with a variable that is against this. The variable does nothing if a `vtcode.toml`, yours or the project's, has
`workspace_trust`: the file that `vtcode init` makes has it, as `full_auto`.

## The MCP servers of a project

Some agents read the MCP servers in the `.mcp.json` of a project themselves. xmide then gives them none of these,
does not ask you about them, and does not say so. If the servers are missing in a chat, that is often why:

- **Grok Build, Kimi Code and Kimchi** start them only in a folder that they trust themselves, and **MiniMax Code
  and Qwen Code** only after a yes to each. That you trust the folder in xmide does not count for them, and none
  of the five asks in a chat. Start the agent once in its own terminal in that folder, or run
  `mcode mcp approve <name>` or `qwen mcp approve <name>` there.
- **CodeBuddy Code, Qoder CLI and Qoder CN** want a yes too. Whether they ask for it in a chat is not known. Of
  **Devin** it is not known if it asks at all.
- **Claude Agent and Jcode** start all of them, without a question.

## What installing them brings

A package can have scripts that run when it is installed, and do more than put the agent there. npm 12 does not
run them unless the line names the package with `--allow-scripts`; npm 11 and older run them all. What was found
is in `install-brings` of the agent, and xmide shows it before the line is run: Bob, Grok Build and Kimi Code have
one. `catalog.toml` names the source beside each. What does not fit there:

- **Bob** gets OfficeCLI with every npm, from the server of its maker or GitHub. The line is that of Bob's page.
  When it is used, OfficeCLI looks for new versions of itself once a day and installs them. Only if somebody starts
  it without any words, it also copies itself into `~/.local/bin`, and puts a skill into the folders of other
  agents, as Claude Code and Codex.
- **Autohand Code** has no install line here. Its package also installs Autohand Computer Use, a program that
  sees the screen and uses the computer, into `~/Applications`, and has macOS ask for Accessibility and Screen
  Recording. It brings two more programs, Zit and ahtraces, and a command called `agent`, as other makers do.

The scripts of Cline, Kilo and OpenCode only put their own program in its place, and that of Cline moves a file
of its own aside. Those of the packages that Auggie, Cline, DeepSeek Harness, Dirac, Gemini CLI, MiniMax Code, Nova
and Qwen Code need are for parts of the agent, as a terminal or a database; that of koffi, which the first and
the third need, was not read. **Not known** is what those of Amp, Factory Droid, Junie, MiniMax Code and both
Qoder do: no source of them was found. Nor was one of Claude Code, whose page says that it links the program into
place. No other package of npm here has one that runs when it is installed, and those for uv are only unpacked.
VT Code is built from its source: its own build scripts only write files for that, and those of the packages it
needs were not looked at.

MiniMax Code and VT Code have a part for using the computer too. Installing them does not set it up or ask for
rights: that of MiniMax Code is a library, Cua Driver, which its source uses only with a plugin of its own, and that
of VT Code only uses a browser in a container, which the user has to build first.

This was read on 2026-12-30, and nothing was installed or run.

## The rules of the list

- A command is one that is installed. Nothing is started with `npx` or `uvx`, which would get
  a package from the network without asking.
- An install line is one command of npm, bun, uv or cargo, the same on every system. An agent
  whose maker only has a script for each system, Homebrew or an archive has none: `how-to-install` says
  so, with the page of the maker if it has one that says how. Nor has one whose line sets up a program that uses the
  computer, and asks for the rights for it.
- What an install line brings beside the agent is read before the line is taken: the scripts of the package
  and of those it needs. What was found is in `install-brings` and above. `test_update.py` has the packages that were
  looked at, and stops at another. **A change is not noticed by the script**: a new version of a package can
  have other scripts.
- fast-agent is started with `--no-shell` in place of `-x`, which the registry has and which gives the model a
  shell and the files. Its maker's page says that tool calls ask first over the protocol, but in its source its
  own shell and files do not: `catalog.toml` names where. Without either, a skill in the folder of the project
  turns them on. So in xmide its model runs no commands and does not read or change files, also if the user's
  configuration of fast-agent has it, but by the MCP servers it has, which ask. If a new version asks before
  its own too, `-x` can be taken, with that as the reason.
- Cursor is named Cursor or Grok Build: its command, `cursor-agent`, can be either. Cursor is now Grok Build, says
  its maker. The script of Grok Build takes that name if it is free, and an update of Cursor's own command can put Grok
  Build in its place. xmide cannot tell the two apart yet. `cursor-agent --version` begins with `grok` if it is
  Grok Build, and `cursor-agent update --channel cursor` goes back, if Cursor's own was there before.
  Only what is true of both is said of it: nothing of its subagents, as Grok Build does not read `.cursor/agents`. The entry
  Grok Build starts `grok`, which is then the same program: it is there twice, once under each name.
- Claude is named Claude Agent, as Anthropic asks. Its adapter and that of Codex are told to run
  the command of the user, not the copy they bring.
- An agent's own interface, in a terminal, is its command alone. Where that is wrong, `terminal`
  says the right one, or that there is none. No argument of it switches off the questions of
  the agent, or gives it a tool that it would not have.
- `unasked` says what an agent does without asking first, as it comes, and the words are those of the list
  above, in one line of at most 500 characters.
  They are read in the source of its tools: the page of fast-agent said that it asks, and so does that of
  Kimi Code of files. What a file of the project can take away is said with it. **A change is not noticed by the
  script**: read it again when an agent has a new version. No agent is given an argument or a variable that
  takes a question away, and `LOOKED_AT` in `update.py` has the only one that looks like it.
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
- `reads-mcp-json` says whether an agent gives itself the servers in the `.mcp.json` of a project, as xmide starts
  it: `true` also if it asks first or wants the folder trusted. Then xmide gives it none, and with `false` it asks you
  about each and gives those with a yes. A wrong one has a price: the servers are missing, or each is there
  twice. So `false` is only there if the source shows that the agent does not read the file and takes the servers
  of a chat. A page that names other files is not enough: those of Kimi Code and Devin do, and both read this
  one too. The others have a reason in `no-reads-mcp-json`. Kimi Code reads only the file at the root of a git
  repository: if you open a folder in it that has one of its own, that one is not used. **A change is not noticed by
  the script**: look at what `catalog.toml` names beside the key when an agent has a new version.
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
  has it beside the table. The agents without roles
  were not read for this, and need no reason.
- Where an agent looks for skills by itself is `skills`, read as `roles` in the pages or the source of its
  maker. An agent has it or a reason in `no-skills`. The first folder of each list goes first. Where the
  maker names several and not their order, all are there, the agent's own first, and `order-known = false` says
  it: a folder left out would hide skills of a stranger's project. Of two with one name in one place xmide then
  says that it is not known which goes first. `others` is where the agent looks too and what a list cannot have,
  as a folder called `skills` in the project itself or every folder that begins with a dot, in a few words that
  go on after "The agent has skills from other folders too, which are not looked in:".
- `first` says whose skill goes first if the user and the project have one with the same name, or `"both"`
  if the agent has the two. It is there only if a page or the source of the maker says it: they differ, and
  Claude has the user's first where for its subagents it has the project's. It is not there either if the
  order goes across the two lists, as that of OpenCode, which `catalog.toml` then has beside the table.
  xmide says of such a skill that it is not known.
- `command` is how a skill is written in a chat, with `{id}` for its name, and only where the maker says it.
  Some pages say it of the agent's own interface, and not of a chat over the protocol. It is only shown to
  the user as something to write, and an agent whose maker does not have one, or where none was found, has
  no `command`. **A change of any of these is not noticed by the script**, as with the other files.
- `updates` says where the newest version of an agent is found and how it updates itself. xmide asks npm for
  the version of the package `npm`, that of the agent's own command and not of its adapter, and tells the user
  when theirs is older. With `run` it offers to run the agent's command with these arguments, as
  `claude update`, in a terminal and after a question. An agent has `run` only if a page or the source of its
  maker says that it finds out how it was installed, or that it says so where it cannot, or if there is only
  one way to install it, as with Auggie: many have an agent from Homebrew or a script, and a second copy from
  npm beside it would be worse than an old one. Where that is not said, as of Devin, Droid and Qoder, or where the
  command installs other programs too, as those of Autohand and Cline, there is only `npm`: the user is told to
  update it as they installed it. `blocked-by` is a variable that forbids
  all updates, and only Claude's is known. The others have a reason in `no-updates`: xmide asks nobody but
  npm, and only compares versions of three numbers. None of these commands was run. **A change is not noticed
  by the script**: look at what `catalog.toml` names beside the table when an agent has a new version, or when
  its install line changes.
- An agent has the generic icon unless `ICONS.md` says why it may have its own.
- Commands and install lines were read in the pages of the makers, but for a few that
  `catalog.toml` names. They were not run, but for OpenCode, which was started with its line and
  answered.
