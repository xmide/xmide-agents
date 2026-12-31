#!/usr/bin/env python3
"""Writes xmide-plugin.toml: the coding agents xmide knows.

    ./update.py               the registry as it is now
    ./update.py --offline     the registry as it was the last time (registry.json)

The agents come from the public registry of the Agent Client Protocol. What it does not say,
or says in a way that does not serve here, is in catalog.toml, which is ours. Both are read,
checked and joined. Two files are written, and only if nothing is wrong:

    registry.json       what is taken from the registry, without the versions, which change
                        every hour, so that a diff shows what it changed
    xmide-plugin.toml   the manifest

An agent has the icon icons/<id>.svg, and icons/<id>-dark.svg for dark themes, if they are
there, and the generic one if not. They are put there by hand, after ICONS.md.

What the registry says ends up as a command that a user runs. So nothing of it is taken that
is not of the few forms checked here, an agent that catalog.toml does not mention stops the
script, and what it writes is to be read by a person, as a diff, before it is committed. That
reading is the real check: what is refused here is a list of cases that are known.

Python 3.11 or later, and nothing else.
"""

import argparse
import json
import re
import sys
import textwrap
import tomllib
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

REGISTRY = "https://cdn.agentclientprotocol.com/registry/v1/latest/registry.json"
MAX_REGISTRY = 4 * 1024 * 1024
MAX_ICON = 32 * 1024
# As the IDE has it (MAX_INSTALL in xm_plugin_api).
MAX_INSTALL = 200
# The same for what an agent does without asking (MAX_UNASKED there).
MAX_UNASKED = 500
# And for what an install line brings and how one without it is installed (MAX_ON_INSTALL and MAX_PAGE there).
MAX_ON_INSTALL, MAX_PAGE = 300, 200
# What nobody sees though Python takes it as printable. The IDE refuses these (is_hidden there).
HIDDEN = re.compile("[\u034f\u115f\u1160\u3164\uffa0\u17b4\u17b5\u180b-\u180f\ufe00-\ufe0f\U000e0000-\U000e0fff]")
# The page of a maker, which the user opens: a server in small letters, with nothing beside it (check_page there).
PAGE = re.compile(r'https://(?:(?!xn--)[a-z0-9-]+\.)+[a-z]+(?:[/?#](?:(?![\\"<>^`{|}])[!-~])*)?')
GENERIC = "icons/generic.svg"
GENERIC_DARK = "icons/generic-dark.svg"

HEAD = """\
# The coding agents xmide knows. No entry: the plugin has no code. The IDE finds them, starts
# them and speaks the Agent Client Protocol to them.
#
# Written by update.py from the registry of the protocol (registry.json) and catalog.toml.
# Do not edit: change catalog.toml and run it again.
id = "xmide.agents"
name = "Coding Agents"
version = "0.1.0"
api_version = "0.1"
# An agent is a program the IDE runs.
capabilities = ["process"]
"""

ID = re.compile(r"[a-z][a-z0-9-]{0,39}")
NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 .()+-]{0,38}[A-Za-z0-9.)+])?")
# A name to look for in PATH, never a path.
PROGRAM = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")
# Programs that run what their arguments say, or get it first: the agent is what is started.
RUNNERS = re.compile(
    r"(?:ba|z|da|k|fi|t?c)?sh|cmd|powershell|pwsh|env|exec|sudo|doas|xargs|nohup|open|start"
    r"|npm|npx|pnpm|pnpx|yarn|bun|bunx|uv|uvx|pip[x0-9.]*|cargo|node|nodejs|deno|python[0-9.]*|ruby|perl"
)
ARGUMENT = re.compile(r"[A-Za-z0-9_./=:-]{1,60}")
VARIABLE = re.compile(r"[A-Z][A-Z0-9_]{0,59}")
VALUE = re.compile(r"[A-Za-z0-9_.-]{0,60}")
NPM = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")
PYPI = re.compile(r"[a-z0-9][a-z0-9._-]*")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+_-]*")
LICENSE = re.compile(r"[A-Za-z0-9 .()+-]{1,60}")
URL = re.compile(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~/@#?=&%+-]*)?")
# Words that are in arguments and variables that take the agent's questions away, which is for
# the user to decide, or that send it to another server or configuration.
REFUSED_WORDS = re.compile(
    r"danger|yolo|bypass|skip|unsafe|sandbox|trust|allow|approv|accept|permission|force|never"
    r"|unattended|unrestricted|full-?access|no-?confirm|dont-?ask"
    r"|yes|^-y$|auto(?![_-]?update)|url|config|endpoint|proxy"
)
# What is taken of the arguments and variables of the registry as it is: it only says that the protocol is
# spoken. The rest has to be in catalog.toml, whole and with the reason, so what is not known here does not
# get through.
PLAIN_ARGS = ([], ["acp"], ["--acp"])
PLAIN = {"args": PLAIN_ARGS, "env": ({},)}
# Variables with such a word that a person has looked at, by agent, each with the only value it may have:
# they give the agent less than it takes without them.
LOOKED_AT = {"vtcode": {"VT_ACP_ZED_WORKSPACE_TRUST": "tools_policy"}}
# Variables that change which code is run or that hold a secret. A table that everyone can
# read has no place for them.
REFUSED_VARIABLES = re.compile(
    r"(?:LD|DYLD|NODE|NPM|BUN|PYTHON|UV|PIP|RUBY|PERL|JAVA|GIT|SSL).*|IFS|.*(?:ENV|SHELL|HOME"
    r"|PATH|EXECUTABLE|BIN|COMMAND|OPT|OPTIONS|EDITOR|PAGER|KEY|TOKEN|SECRET|PASSWORD|HOST)"
)
# The managers of packages that work the same on every system. An install line is one of these
# commands with packages and options of this list: there is no room for another command.
MANAGERS = ("npm install -g ", "bun install -g ", "uv tool install ", "cargo install ")
OPTION = re.compile(
    r"-U|--locked|--ignore-scripts(?:=false)?|--include=optional|--python"
    r"|--allow-scripts=[a-z0-9@/,._-]+|--registry=https://registry\.npmjs\.org/"
)
PACKAGE = re.compile(rf"(?:{NPM.pattern})(?:@latest)?")

# What the IDE takes of the roles of an agent (manifest/agent_roles.rs in xm_plugin_api). A folder is
# in the user's or in the project's: names with / between them, none of which is . or .., or ends or
# starts in a way that a system reads as another. The last one is what agents call the folder.
FOLDER = re.compile(r"(?:(?! )[A-Za-z0-9 ._+@-]*[A-Za-z0-9_+@-]/)+agents?")
MAX_FOLDER, MAX_FOLDERS = 200, 8
WORD = re.compile(r"[A-Za-z0-9._-]{1,60}")
SEPARATOR = re.compile(r"[!-/:-@\[-`{-~]{1,4}")
MAX_NEW, MAX_NEW_TEXT = 20, 200
ENDINGS = {"markdown": ".md", "toml": ".toml"}
PARTS = {"name", "description", "instructions", "tools", "model", "colour"}
# In the order in which they are written.
ROLE_KEYS = (
    "format", "user", "user-variable", "project", "id", "path-separator", "endings", "first",
    "session-option", "keys", "empty-tools", "colours", "new",
)  # fmt: skip
# The files with instructions that an agent reads by itself (manifest/agent_instructions.rs there). In
# the order in which they are written.
INSTRUCTION_KEYS = ("reads", "user", "user-fallback", "user-variable", "project", "project-fallback")
INSTRUCTION_FILE = re.compile(
    r"(?:(?! )[A-Za-z0-9 ._+@-]*[A-Za-z0-9_+@-]/)*(?! |\._)[A-Za-z0-9 ._+@-]*[A-Za-z0-9_+@-]\.md"
)
# Where an agent looks for skills (manifest/agent_skills.rs there). In the order in which they are written.
SKILL_KEYS = ("user", "user-variable", "project", "id", "first", "order-known", "others", "command")
SKILL_FOLDER = re.compile(FOLDER.pattern.removesuffix("agents?") + "skills")
SKILL_COMMAND = re.compile(r"/[!-z|~]*\{id\}[!-z|~]*")
MAX_SKILL_COMMAND, MAX_SKILL_OTHERS = 60, 160
# Where the newest version of an agent is found (manifest/agent_updates.rs there). In the same order.
UPDATE_KEYS = ("npm", "channel", "run", "blocked-by")
CHANNEL = re.compile(r"[A-Za-z0-9._-]{1,60}")
MAX_RUN = 10
# What is kept in catalog.toml only.
OUR_KEYS = {"read-in"}
# Why an agent has none of the keys below: there is none, it cannot be said in a manifest or done, or not
# enough is known.
NO_REASONS = {"none", "cannot", "unknown"}
# The keys that an agent has, or a reason in the table no-<key> of catalog.toml.
NEED_REASONS = ("roles", "skills", "terminal-resume", "connector-sign-in", "reads-mcp-json", "updates")

# What catalog.toml may say of an agent.
KEYS = {
    "id", "name", "program", "args", "registry-args", "env", "registry-env", "install",
    "install-brings", "how-to-install", "no-install", "command",
    "command-env", "command-install", "command-install-brings", "terminal", "terminal-resume",
    "connector-sign-in", "reads-mcp-json", "note", "unasked", "read-in", "roles", "instructions",
    "skills", "updates",
}  # fmt: skip
SVG = "{http://www.w3.org/2000/svg}"
DRAWN = {
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "defs",
    "linearGradient", "radialGradient", "stop", "clipPath", "mask", "title", "desc",
}  # fmt: skip


class Wrong(Exception):
    """Something that is not taken, said for whoever runs the script."""


def text(what, value, form):
    """`value`, which must be a text of `form` from its first character to its last."""
    if not isinstance(value, str) or not form.fullmatch(value):
        raise Wrong(f"{what}: {value!r} is not taken")
    return value


def a_table(what, value):
    if not isinstance(value, dict):
        raise Wrong(f"{what}: {value!r:.60} is not a table")
    return value


def check_program(what, program):
    if RUNNERS.fullmatch(text(what, program, PROGRAM)):
        raise Wrong(f"{what}: {program!r} runs other programs")
    return program


def check_args(args, what="args"):
    if not isinstance(args, list):
        raise Wrong(f"{what}: {args!r} is not a list")
    for arg in args:
        if REFUSED_WORDS.search(text(what, arg, ARGUMENT).lower()):
            raise Wrong(f"{what}: {arg!r} is not one for a catalog")
    return args


def check_registry(what, sent, ours):
    """`sent`, the args or the env of the registry: a person has looked at it if it is not plain, in `ours`."""
    key, plain = f"registry-{what}", sent in PLAIN[what]
    if what in ours:
        if key in ours:
            raise Wrong(f"{key}: {what} says others")
        return
    if key not in ours:
        if not plain:
            raise Wrong(f"{what}: the registry has {sent}: say in {key} why they are taken, or others in {what}")
        return
    said = a_table(key, ours[key])
    if said.keys() != {what, "why"}:
        raise Wrong(f"{key}: has {what} and why, and nothing else")
    if not (isinstance(said["why"], str) and said["why"].strip() and said["why"].isprintable()):
        raise Wrong(f"{key}.why: must be one line of text")
    if plain:
        raise Wrong(f"{key}: the registry has {sent}, which needs no reason")
    if said[what] != sent:
        raise Wrong(f"{key}: the registry has {sent} now, and not {said[what]!r:.200}")


def check_line(what, value, most):
    """`value` must be one line that a person can read."""
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > most:
        raise Wrong(f"{what}: {value!r:.60} is not a line of at most {most} characters")
    if hidden := HIDDEN.search(value):
        raise Wrong(f"{what}: has the character U+{ord(hidden[0]):04X}, which is not seen")


def without_the_key(agent):
    """What xmide takes as the own interface without `terminal` (own_interface in xm_plugin_api)."""
    return [agent.get("command", agent["program"])] if "command" in agent or agent["args"] else []


def check_terminal(agent):
    """The command of the agent's own interface, which may be none, where xmide has to be told."""
    command = agent["terminal"]
    if not isinstance(command, list):
        raise Wrong(f"terminal: {command!r} is not a list")
    if command:
        check_program("terminal", command[0])
        check_args(command[1:], "terminal")
    if command == without_the_key(agent):
        raise Wrong("terminal: is what it would be without saying it")


def check_terminal_resume(agent):
    """The arguments with which that interface goes on with a chat: {id}, once, is where its id goes."""
    args = agent["terminal-resume"]
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        raise Wrong(f"terminal-resume: {args!r:.60} is not a list of texts")
    if sum(arg.count("{id}") for arg in args) != 1:
        raise Wrong("terminal-resume: {id} is needed, once")
    # Another brace is no part of an argument.
    check_args([arg.replace("{id}", "id") for arg in args], "terminal-resume")
    if not agent.get("terminal", without_the_key(agent)):
        raise Wrong("terminal-resume: the agent has no interface of its own")


def check_env(env, looked_at={}):
    for name, value in a_table("env", env).items():
        if name in looked_at and looked_at[name] == value:
            continue
        refused = REFUSED_VARIABLES.fullmatch(text("env", name, VARIABLE))
        words = f"{name}\n{text(f'env.{name}', value, VALUE)}".lower().split("\n")
        if refused or any(map(REFUSED_WORDS.search, words)):
            raise Wrong(f"env: {name}={value} is not one for a catalog")
    return env


def one_of(what, value, known):
    if not isinstance(value, str) or value not in known:
        raise Wrong(f"{what}: {value!r:.60} is not one of {', '.join(sorted(known))}")
    return value


def a_list(what, values, most):
    """`values`, a list with something in it, each once."""
    if not isinstance(values, list) or not 0 < len(values) <= most:
        raise Wrong(f"{what}: {values!r:.60} is not a list of 1 to {most}")
    if any(value in values[:at] for at, value in enumerate(values)):
        raise Wrong(f"{what}: one is there twice")
    return values


def check_folder(what, folder, form=FOLDER):
    if len(text(what, folder, form)) > MAX_FOLDER:
        raise Wrong(f"{what}: longer than {MAX_FOLDER} characters")


def check_user_variable(its):
    if text("user-variable", its["user-variable"], VARIABLE) in {"HOME", "PATH"}:
        raise Wrong("user-variable: is not of the agent")
    if "user" not in its:
        raise Wrong("user-variable: there is no user")


def check_role_keys(roles, ending):
    """What the agent calls each part of a role, and what goes with that."""
    keys = a_table("keys", roles.get("keys", {}))
    for part, key in keys.items():
        text(f"keys.{one_of('keys', part, PARTS)}", key, WORD)
    if len(set(keys.values())) < len(keys):
        raise Wrong("keys: two parts have the same")
    if roles["id"] != "path" and "name" not in keys:
        raise Wrong("keys.name: is needed, the agent goes by it")
    if ("instructions" in keys) != (ending == ".toml"):
        raise Wrong("keys.instructions: is for toml, and needed there")
    if ("colours" in roles) != ("colour" in keys):
        raise Wrong("colours: goes with keys.colour")
    if roles.get("colours", "hex") != "hex":
        for name in a_list("colours", roles["colours"], 60):
            text("colours", name, WORD)
    if "empty-tools" in roles:
        one_of("empty-tools", roles["empty-tools"], {"all", "none"})
        if "tools" not in keys:
            raise Wrong("empty-tools: there is no keys.tools")
    new = a_table("new", roles.get("new", {}))
    if len(new) > MAX_NEW:
        raise Wrong(f"new: more than {MAX_NEW} keys")
    for key, value in new.items():
        if text("new", key, WORD) in keys.values():
            raise Wrong(f"new.{key}: is one of keys")
        if not isinstance(value, str) or not value.isprintable() or len(value) > MAX_NEW_TEXT:
            raise Wrong(f"new.{key}: {value!r:.60} is not a line of at most {MAX_NEW_TEXT} characters")


def check_roles(roles):
    """Where the subagents of an agent are and how they are written: the IDE reads and writes there."""
    if unknown := a_table("roles", roles).keys() - OUR_KEYS - set(ROLE_KEYS):
        raise Wrong(f"{sorted(unknown)} are not known")
    ending = ENDINGS[one_of("format", roles.get("format"), ENDINGS)]
    one_of("id", roles.get("id"), {"name", "path", "name-or-path"})
    text("read-in", roles.get("read-in"), URL)
    if not roles.keys() & {"user", "project"}:
        raise Wrong("user or project: one of them is needed")
    if "user" in roles:
        check_folder("user", roles["user"])
    if "user-variable" in roles:
        check_user_variable(roles)
    if "project" in roles:
        for folder in a_list("project", roles["project"], MAX_FOLDERS):
            check_folder("project", folder)
    # The IDE would take the project's: who wins has to be read, and not left to that.
    if ("first" in roles) != ("user" in roles and "project" in roles):
        raise Wrong("first: is needed with user and project, and only then")
    one_of("first", roles.get("first", "project"), {"user", "project"})
    if "session-option" in roles:
        text("session-option", roles["session-option"], WORD)
    if "path-separator" in roles:
        text("path-separator", roles["path-separator"], SEPARATOR)
    if "endings" in roles:
        for end in a_list("endings", roles["endings"], MAX_FOLDERS):
            if not text("endings", end, WORD).startswith(".") or not end.endswith(ending):
                raise Wrong(f"endings: {end!r} does not start with . and end in {ending}")
    check_role_keys(roles, ending)


def check_instructions(its):
    """Which files an agent reads by itself: the IDE looks whether they are there, and opens them."""
    if unknown := a_table("instructions", its).keys() - OUR_KEYS - set(INSTRUCTION_KEYS):
        raise Wrong(f"{sorted(unknown)} are not known")
    text("read-in", its.get("read-in"), URL)
    if not its.keys() & {"user", "project"}:
        raise Wrong("user or project: one of them is needed")
    for key in INSTRUCTION_KEYS:
        if key in its and key not in {"reads", "user-variable"}:
            for file in a_list(key, its[key], MAX_FOLDERS):
                check_folder(key, file, INSTRUCTION_FILE)
                if key.startswith("user") and "/" not in file:
                    raise Wrong(f"{key}: {file!r} is not in a folder of the user's")
    # "all" is what it is without the key.
    if "reads" in its and its["reads"] != "first":
        raise Wrong(f"reads: {its['reads']!r:.60} is not \"first\"")
    for key in ("user", "project"):
        if other := its.get(f"{key}-fallback"):
            if "reads" in its:
                raise Wrong(f"{key}-fallback: is not for reads = \"first\", which has all in {key}")
            if key not in its:
                raise Wrong(f"{key}-fallback: there is no {key}")
            # On most disks of macOS and Windows they are one also if they are written another way.
            if {it.lower() for it in its[key]} & {it.lower() for it in other}:
                raise Wrong(f"{key}-fallback: one is in {key} already")
    if "user-variable" in its:
        check_user_variable(its)


def check_skills(its):
    """Where an agent looks for skills: the IDE reads the names of what is there and each SKILL.md."""
    if unknown := a_table("skills", its).keys() - OUR_KEYS - set(SKILL_KEYS):
        raise Wrong(f"{sorted(unknown)} are not known")
    text("read-in", its.get("read-in"), URL)
    one_of("id", its.get("id"), {"name", "path", "name-or-path"})
    places = its.keys() & {"user", "project"}
    if not places:
        raise Wrong("user or project: one of them is needed")
    for key in places:
        for folder in a_list(key, its[key], MAX_FOLDERS):
            check_folder(key, folder, SKILL_FOLDER)
    if "user-variable" in its:
        check_user_variable(its)
    # Without it the IDE says that it is not known, which may be so.
    if "first" in its:
        one_of("first", its["first"], {"user", "project", "both"})
        if len(places) < 2:
            raise Wrong("first: is only for user and project")
    # That it is known is what it is without the key.
    if its.get("order-known") is not False and "order-known" in its:
        raise Wrong(f"order-known: {its['order-known']!r:.60} is not false")
    if "others" in its:
        check_line("others", its["others"], MAX_SKILL_OTHERS)
    if "command" in its and len(text("command", its["command"], SKILL_COMMAND)) > MAX_SKILL_COMMAND:
        raise Wrong(f"command: longer than {MAX_SKILL_COMMAND} characters")


def check_updates(its):
    """Where the newest version is found: the IDE asks npm for it, and runs the agent with `run`."""
    if unknown := a_table("updates", its).keys() - OUR_KEYS - set(UPDATE_KEYS):
        raise Wrong(f"{sorted(unknown)} are not known")
    text("read-in", its.get("read-in"), URL)
    text("npm", its.get("npm"), NPM)
    if text("channel", its.get("channel", "stable"), CHANNEL) == "latest":
        raise Wrong("channel: is what it would be without saying it")
    if "run" in its:
        check_args(a_list("run", its["run"], MAX_RUN), "run")
    if "blocked-by" in its:
        text("blocked-by", its["blocked-by"], VARIABLE)


def check_install(line):
    manager = next((it for it in MANAGERS if isinstance(line, str) and line.startswith(it)), None)
    if manager is None:
        raise Wrong(f"install: {line!r} is not a command of {', '.join(m.strip() for m in MANAGERS)}")
    words = line.removeprefix(manager).split(" ")
    for word in words:
        if not OPTION.fullmatch(word) and not PACKAGE.fullmatch(word):
            raise Wrong(f"install: {word!r} is not taken in {line!r}")
    if not any(PACKAGE.fullmatch(word) for word in words):
        raise Wrong(f"install: {line!r} names no package")
    if len(line) > MAX_INSTALL:
        raise Wrong(f"install: longer than {MAX_INSTALL} characters")
    return line


def check_how_to_install(how):
    how = a_table("how-to-install", how)
    if not how.keys() <= {"says", "page"} or "says" not in how:
        raise Wrong(f"how-to-install: has says, and page if there is one, and not {sorted(how)}")
    check_line("how-to-install.says", how["says"], MAX_ON_INSTALL)
    if "page" in how and len(text("how-to-install.page", how["page"], PAGE)) > MAX_PAGE:
        raise Wrong(f"how-to-install.page: longer than {MAX_PAGE} characters")


def without_version(package, form, mark):
    """The name in `name@1.2.3`: a scope starts with the same mark."""
    if not isinstance(package, str):
        raise Wrong(f"package: {package!r} is not taken")
    name, found, version = package.rpartition(mark)
    if not found or not name:
        name, version = package, "0"
    text("version", version, VERSION)
    return text("package", name, form)


def of_binary(systems):
    """What the archives of all systems have in common. The archives are not used."""
    if not a_table("binary", systems):
        raise Wrong("binary: no system")
    names, ways = set(), []
    for system in systems.values():
        a_table("binary", system)
        name = str(system.get("cmd")).replace("\\", "/").rsplit("/", 1)[-1]
        names.add(text("cmd", re.sub(r"\.(?:exe|cmd)$", "", name), PROGRAM))
        way = {"args": check_args(system.get("args") or [])}
        way["env"] = check_env(system.get("env") or {})
        if way not in ways:
            ways.append(way)
    if len(ways) > 1:
        raise Wrong("binary: the arguments are not the same on every system")
    return {"commands": sorted(names), **ways[0]}


def taken(agent):
    """What is taken from an entry of the registry, checked."""
    if not isinstance(agent, dict):
        raise Wrong("not an entry")
    kept = {"id": text("id", agent.get("id"), ID), "name": text("name", agent.get("name"), NAME)}
    for key, form in (("license", LICENSE), ("repository", URL), ("website", URL)):
        if agent.get(key):
            kept[key] = text(key, agent[key], form)
    ways = agent.get("distribution")
    if not isinstance(ways, dict) or not ways or not ways.keys() <= {"npx", "uvx", "binary"}:
        raise Wrong(f"distribution: {ways!r:.80} is not known")
    for kind, form, mark in (("npx", NPM, "@"), ("uvx", PYPI, "@")):
        if kind in ways:
            way = a_table(kind, ways[kind])
            package = way.get("package")
            if kind == "uvx" and isinstance(package, str):
                package = package.replace("==", "@")
            kept[kind] = {
                "package": without_version(package, form, mark),
                "args": check_args(way.get("args") or []),
                "env": check_env(way.get("env") or {}),
            }
    if "binary" in ways:
        kept["binary"] = of_binary(ways["binary"])
    return kept


def read_registry(data):
    """The entries of the registry, each reduced to what is taken from it, by id."""
    agents = data.get("agents") if isinstance(data, dict) else None
    if not isinstance(agents, list) or not agents:
        raise Wrong("the registry has no agents")
    kept, problems = {}, []
    for agent in agents:
        name = agent.get("id") if isinstance(agent, dict) else None
        try:
            entry = taken(agent)
            if entry["id"] in kept:
                raise Wrong("it is there twice")
            kept[entry["id"]] = entry
        except Wrong as wrong:
            problems.append(f"registry: {name!r:.60}: {wrong}")
    if problems:
        raise Wrong("\n".join(problems))
    return dict(sorted(kept.items()))


def joined(key, entry, ours):
    """An agent of the manifest: `entry` of the registry, if there is one, under `ours`."""
    if unknown := ours.keys() - KEYS:
        raise Wrong(f"{sorted(unknown)} are not keys of an agent")
    # What to install is what npx or uvx would run each time.
    base = {"id": key, "args": [], "env": {}}
    if entry:
        way = entry.get("npx") or entry.get("uvx") or entry["binary"]
        for what in PLAIN:
            check_registry(what, way[what], ours)
        base |= {"name": entry["name"], "args": way["args"], "env": way["env"]}
        if "npx" in entry:
            base["install"] = f"npm install -g {entry['npx']['package']}"
        elif "uvx" in entry:
            base["install"] = f"uv tool install {entry['uvx']['package']}"
        if len(commands := entry.get("binary", {}).get("commands", [])) == 1:
            base["program"] = commands[0]
    elif said := [key for key in ("registry-args", "registry-env") if key in ours]:
        raise Wrong(f"{said[0]}: the agent is not in the registry")
    for field in ("id", "name", "program", "args", "env", "install"):
        if field in ours and base.get(field) == ours[field]:
            raise Wrong(f"{field}: is what it would be without saying it")
    agent = base | ours
    if "program" not in agent:
        raise Wrong("program: the registry does not say the name of the installed command")

    text("id", agent["id"], ID)
    text("name", agent.get("name"), NAME)
    check_program("program", agent["program"])
    check_args(agent["args"])
    check_env(agent["env"], LOOKED_AT.get(agent["id"], {}))
    if "read-in" in ours:
        text("read-in", ours["read-in"], URL)
    # The IDE says how to get the agent's own command. Of an adapter there is only the comment.
    reason = "no-install" if "command" in agent else "how-to-install"
    if reason in ours:
        if "install" in ours:
            raise Wrong(f"install and {reason} are both there")
        agent.pop("install", None)
    pairs = [("install", reason)]
    if "command" in agent:
        check_program("command", agent["command"])
        text("command-env", agent.get("command-env"), VARIABLE)
        pairs.append(("command-install", "how-to-install"))
    elif agent.keys() & {"command-env", "command-install", "command-install-brings", "no-install"}:
        raise Wrong("command: is missing")
    if "terminal" in agent:
        check_terminal(agent)
    if "terminal-resume" in agent:
        check_terminal_resume(agent)
    for key in ("connector-sign-in", "reads-mcp-json"):
        if not isinstance(agent.get(key, True), bool):
            raise Wrong(f"{key}: {agent[key]!r:.60} is not true or false")
    checks = {"roles": check_roles, "instructions": check_instructions, "skills": check_skills, "updates": check_updates}
    for key, check in checks.items():
        if key in agent:
            try:
                check(agent[key])
            except Wrong as wrong:
                raise Wrong(f"{key}: {wrong}") from None
    for line, reason in pairs:
        if (line in agent) == (reason in agent):
            raise Wrong(f"{line} or {reason}: one of them is needed")
        if line in agent:
            check_install(agent[line])
        if (brings := f"{line}-brings") in agent:
            if line not in agent:
                raise Wrong(f"{brings}: there is no {line} that brings it")
            check_line(brings, agent[brings], MAX_ON_INSTALL)
    if "how-to-install" in agent:
        check_how_to_install(agent["how-to-install"])
    if "unasked" in agent:
        check_line("unasked", agent["unasked"], MAX_UNASKED)
    for field in ("note", "no-install"):
        if field in agent and not (isinstance(agent[field], str) and agent[field].isprintable()):
            raise Wrong(f"{field}: must be one line of text")
    return agent


def table(values):
    return "{ " + ", ".join(f"{key} = {json.dumps(value)}" for key, value in values.items()) + " }"


def its_table(agent, name, keys):
    """The lines of the table `name` of an agent, if it has one."""
    if name not in agent:
        return []
    said = [(key, agent[name][key]) for key in keys if key in agent[name]]
    said = [f"{key} = {table(it) if isinstance(it, dict) else json.dumps(it)}" for key, it in said]
    return ["", f"[contributes.agents.{name}]", *said]


def written(agent, drawn):
    """The agent as a piece of the manifest. `drawn` are the icons there are."""
    notes = [agent.get("note")]
    if "no-install" in agent:
        notes.append(f"No install line of the adapter: {agent['no-install']}")
    lines = [""]
    for note in filter(None, notes):
        lines += textwrap.wrap(note, 98, initial_indent="# ", subsequent_indent="# ")
    light, dark = f"icons/{agent['id']}.svg", f"icons/{agent['id']}-dark.svg"
    if light not in drawn:
        light, dark = GENERIC, GENERIC_DARK

    def got(line):
        """How to get a program, and what else that brings."""
        keys = {line: "install", f"{line}-brings": "install-brings"}
        return [f"{name} = {json.dumps(agent[key])}" for key, name in keys.items() if key in agent]

    def speaks():
        out = [f"program = {json.dumps(agent['program'])}"]
        if agent["args"]:
            out.append(f"args = {json.dumps(agent['args'])}")
        if agent["env"]:
            out.append(f"env = {table(agent['env'])}")
        return out + got("install")

    lines += ["[[contributes.agents]]", f"id = {json.dumps(agent['id'])}"]
    lines += [f"name = {json.dumps(agent['name'])}", f"icon = {json.dumps(light)}"]
    if dark in drawn:
        lines.append(f"icon_dark = {json.dumps(dark)}")
    own = ("terminal", "terminal-resume", "connector-sign-in", "reads-mcp-json", "unasked")
    how = agent.get("how-to-install")
    its_own = [f"how-to-install = {table(how)}"] if how else []
    its_own += [f"{key} = {json.dumps(agent[key])}" for key in own if key in agent]
    tables = {"roles": ROLE_KEYS, "instructions": INSTRUCTION_KEYS, "skills": SKILL_KEYS, "updates": UPDATE_KEYS}
    files = [line for name, keys in tables.items() for line in its_table(agent, name, keys)]
    if "command" not in agent:
        return [*lines, *speaks(), *its_own, *files]
    lines.append(f"program = {json.dumps(agent['command'])}")
    lines += [*got("command-install"), *its_own, "", "[contributes.agents.adapter]", *speaks()]
    return [*lines, f"command-env = {json.dumps(agent['command-env'])}", *files]


def without(what, reasons, ours):
    """What is wrong in `reasons`, why agents have no `what`: each of `ours` has it or a reason."""
    table = f"no-{what}"
    problems = [f"{table}: {kind!r} is not known" for kind in reasons.keys() - NO_REASONS]
    said = [(key, why) for kind in reasons.values() for key, why in a_table(table, kind).items()]
    for key, why in said:
        if not (isinstance(why, str) and why and why.isprintable()):
            problems.append(f"{table}: {key}: must be one line of text")
    named = [key for key, _ in said]
    problems += [f"{table}: {key}: is there twice" for key in {it for it in named if named.count(it) > 1}]
    problems += [f"{table}: {key}: is not an agent of the catalog" for key in set(named) - ours.keys()]
    for key, mine in ours.items():
        if (what in mine) == (key in named):
            problems.append(f"{key}: needs {what}, or a reason in {table}, and not both")
    return problems


def joined_all(registry, catalog):
    """The agents of the manifest, by name. Everything that is wrong is said at once."""
    if unknown := catalog.keys() - {"agents", "own", "left-out"} - {f"no-{key}" for key in NEED_REASONS}:
        raise Wrong(f"catalog.toml: {sorted(unknown)} are not known")
    ours, own = catalog.get("agents", {}), catalog.get("own", {})
    left_out = catalog.get("left-out", {})
    problems = [f"{key}: is new in the registry: say something of it, or leave it out"
                for key in registry.keys() - ours.keys() - left_out.keys()]  # fmt: skip
    problems += [f"{key}: is not in the registry any more" for key in (ours.keys() | left_out.keys()) - registry.keys()]
    problems += [f"{key}: is left out and is not" for key in ours.keys() & left_out.keys()]
    problems += [f"{key}: is in the registry now" for key in own.keys() & registry.keys()]
    for key in NEED_REASONS:
        problems += without(key, catalog.get(f"no-{key}", {}), ours | own)
    agents = []
    for key, entry, mine in [(key, registry.get(key), it) for key, it in ours.items()] + [
        (key, None, it) for key, it in own.items()
    ]:
        try:
            agents.append(joined(key, entry, mine))
        except Wrong as wrong:
            problems.append(f"{key}: {wrong}")
    for what in ("id", "name"):
        seen = [agent[what].lower() for agent in agents]
        problems += [f"{it}: two agents have this {what}" for it in sorted({it for it in seen if seen.count(it) > 1})]
    if problems:
        raise Wrong("\n".join(f"catalog.toml: {it}" for it in sorted(problems)))
    return sorted(agents, key=lambda agent: (agent["name"].lower(), agent["id"]))


def manifest(agents, drawn=(GENERIC, GENERIC_DARK)):
    return HEAD + "\n".join(line for agent in agents for line in written(agent, drawn)) + "\n"


def check_icon(data):
    """`data` must be a drawing the IDE can draw, and that is nothing but a drawing."""
    if len(data) > MAX_ICON:
        raise Wrong(f"it is larger than {MAX_ICON // 1024} KB")
    # Before it is parsed: entities can make a small file huge.
    if b"<!" in re.sub(rb"<!--.*?-->", b"", data, flags=re.S):
        raise Wrong("it has a declaration")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise Wrong(f"it is not an SVG image: {error}") from None
    for element in root.iter():
        name = str(element.tag).removeprefix(SVG)
        # Text is not drawn, and scripts, styles and pictures are not for an icon.
        if name not in DRAWN:
            raise Wrong(f"it has <{name}>, which is not for an icon")
        for key, value in element.attrib.items():
            key = key.rsplit("}", 1)[-1].lower()
            elsewhere = re.search(r"url\((?!#)", value) or (key == "href" and value[:1] != "#")
            if key.startswith("on") or elsewhere:
                raise Wrong(f"it has {key}={value!r:.60}")
    sizes = root.get("viewBox", "").replace(",", " ").split()[2:]
    try:
        width, height = map(float, sizes or (root.get("width", ""), root.get("height", "")))
    except ValueError:
        raise Wrong("it has no size") from None
    if width <= 0 or abs(width - height) > 0.01 * width:
        raise Wrong(f"it is {width} x {height}; it must be square")


def fetch(url, limit):
    """The file at `url`, if it is there and not on another server, and is not too large."""
    request = urllib.request.Request(url, headers={"User-Agent": "xmide-agents-update"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        if answer.url != url:
            raise Wrong(f"{url}: leads to {answer.url}")
        data = answer.read(limit + 1)
    if len(data) > limit:
        raise Wrong(f"{url}: is larger than {limit // 1024} KB")
    return data


def icons(agents, folder):
    """The icons there are, checked: each is of an agent, or the generic one."""
    drawn = {f"icons/{file.name}": file for file in (folder / "icons").iterdir()}
    named = {f"icons/{agent['id']}{end}.svg" for agent in agents for end in ("", "-dark")}
    generic = {GENERIC, GENERIC_DARK}
    if stray := drawn.keys() - named - generic - {"icons/.DS_Store"}:
        raise Wrong(f"{', '.join(sorted(stray))}: no agent has it")
    if missing := generic - drawn.keys():
        raise Wrong(f"{', '.join(sorted(missing))}: is not there")
    for path in sorted(drawn.keys() & (named | generic)):
        try:
            check_icon(drawn[path].read_bytes())
        except Wrong as wrong:
            raise Wrong(f"{path}: {wrong}") from None
    return drawn.keys()


def commands(text):
    """What is run for each agent of a manifest: all but how it looks, what is known and where its files are."""
    agents = tomllib.loads(text).get("contributes", {}).get("agents", [])
    others = {
        "name", "icon", "icon_dark", "connector-sign-in", "reads-mcp-json", "unasked", "roles", "instructions", "skills",
        "install-brings", "how-to-install",
    }  # fmt: skip

    def run(its):
        return {key: run(it) if key == "adapter" else it for key, it in its.items() if key not in others}

    return {it["id"]: run(it) for it in agents}


def other_interfaces(before, after):
    """The agents whose own interface is now another program than their command, and which."""
    def opens(agents, it):
        return [agents.get(it, {}).get(key) for key in ("program", "terminal")]

    changed = [it for it in after if opens(after, it) != opens(before, it)]
    commands = {it: after[it].get("terminal") or [after[it]["program"]] for it in sorted(changed)}
    return [f"{it} ({' '.join(command)})" for it, command in commands.items() if command[0] != after[it]["program"]]


def role_folders(text):
    """Where the roles of each agent of a manifest are, as a person reads it."""
    agents = tomllib.loads(text).get("contributes", {}).get("agents", [])
    folders = {}
    for roles, name in ((it["roles"], it["id"]) for it in agents if "roles" in it):
        moved = [f"${roles['user-variable']}"] if "user-variable" in roles else []
        user = [f"~/{roles['user']}"] if "user" in roles else []
        folders[name] = ", ".join(user + moved + roles.get("project", []))
    return folders


def other_folders(before, after):
    """The agents whose roles are now read and written somewhere else, and where."""
    changed = sorted(it for it in before.keys() | after.keys() if before.get(it) != after.get(it))
    return [f"{it} ({after.get(it, 'none')})" for it in changed]


def update(folder, offline):
    """Writes the files that change. Their names, the agents whose commands are others, those of
    them with another program for their own interface, and those with other folders for roles."""
    kept, plugin = folder / "registry.json", folder / "xmide-plugin.toml"
    if offline:
        registry = json.loads(kept.read_text())
    else:
        registry = read_registry(json.loads(fetch(REGISTRY, MAX_REGISTRY)))
    agents = joined_all(registry, tomllib.loads((folder / "catalog.toml").read_text()))
    texts = {} if offline else {kept: json.dumps(registry, indent=2) + "\n"}
    texts[plugin] = manifest(agents, icons(agents, folder))
    old = plugin.read_text() if plugin.is_file() else ""
    folders = other_folders(role_folders(old), role_folders(texts[plugin]))
    before, after = commands(old), commands(texts[plugin])
    others = sorted(it for it in before.keys() | after.keys() if before.get(it) != after.get(it))
    changed = [file for file, text in texts.items() if not file.is_file() or file.read_text() != text]
    for file in changed:
        file.write_text(texts[file])
    return [file.name for file in changed], others, other_interfaces(before, after), folders


def main():
    parser = argparse.ArgumentParser(description="Writes the catalog of coding agents again.")
    parser.add_argument("--offline", action="store_true", help="from registry.json, without the network")
    try:
        changed, others, interfaces, folders = update(Path(__file__).resolve().parent, parser.parse_args().offline)
    except (Wrong, OSError, ValueError) as error:
        sys.exit(f"Nothing was written.\n{error}")
    print(f"Changed: {', '.join(changed) or 'nothing'}.")
    if others:
        print(f"What is run or installed is new or another for: {', '.join(others)}.")
    if interfaces:
        print(f"A program that is not the agent's command opens in a terminal for: {', '.join(interfaces)}.")
    if folders:
        print("xmide reads and writes subagents in another folder for:", *folders, sep="\n  ")


if __name__ == "__main__":
    main()
