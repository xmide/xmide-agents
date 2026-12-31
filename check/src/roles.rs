//! That the code of xmide reads a role of each agent in the form of the pages that `catalog.toml`
//! names, by the keys of the manifest, and makes a new one in that form. The files are ours.
//!
//! Where the folders are, the variable that moves them, who wins and which colours there are is
//! taken from the manifest here, so a wrong one is not seen: `test_update.py` has the folders and
//! who wins, written by hand. All is done in a folder of its own: nothing of the user is read, and
//! no agent is started.

use std::path::{Path, PathBuf};
use std::{env, fs, process};

use xm_agents::{RoleFormat, RoleId, RoleList, RoleRules, RoleUse, RoleValue};
use xm_plugin_api::{AgentRoleFormat, AgentRoleId, AgentRoleOwner, AgentRolesContribution};

const DESCRIPTION: &str = "Reviews a change, before it is committed";
const WORK: &str = "Read the change.\nSay what is wrong.\n";

struct Case {
    agent: &'static str,
    /// The names of two tools and of a model, and a colour, for those that have them.
    tools: Option<[&'static str; 2]>,
    model: Option<&'static str>,
    colour: Option<&'static str>,
    /// What is before the instructions in a file as the documentation shows it. Its name is
    /// `reviewer`.
    shown: &'static str,
    /// The same in a new one, made by xmide with the same.
    made: &'static str,
}

const fn case(agent: &'static str, shown: &'static str, made: &'static str) -> Case {
    Case {
        agent,
        tools: None,
        model: None,
        colour: None,
        shown,
        made,
    }
}

const CASES: &[Case] = &[
    Case {
        tools: Some(["Read", "Grep"]),
        model: Some("sonnet"),
        colour: Some("cyan"),
        ..case(
            "claude",
            "name: reviewer\ndescription: {d}\ntools: Read, Grep\nmodel: sonnet\ncolor: cyan",
            "name: reviewer\ndescription: {d}\ntools: [Read, Grep]\nmodel: sonnet\ncolor: cyan",
        )
    },
    Case {
        model: Some("gpt-6-luna"),
        ..case(
            "codex",
            "name = \"reviewer\"\ndescription = \"{d}\"\nmodel = \"gpt-6-luna\"\nmodel_reasoning_effort = \"high\"",
            "name = \"reviewer\"\ndescription = \"{d}\"\nmodel = \"gpt-6-luna\"",
        )
    },
    Case {
        model: Some("anthropic/claude-sonnet-5-5#high"),
        colour: Some("#ff6b6b"),
        ..case(
            "opencode",
            "description: {d}\nmode: subagent\nmodel: anthropic/claude-sonnet-5-5#high\ncolor: \"#ff6b6b\"\npermissions:\n  - action: edit\n    resource: \"*\"\n    effect: deny",
            "description: {d}\nmodel: \"anthropic/claude-sonnet-5-5#high\"\ncolor: \"#ff6b6b\"\nmode: subagent",
        )
    },
    Case {
        tools: Some(["read_file", "run_command"]),
        model: Some("pro"),
        ..case(
            "antigravity",
            "name: reviewer\ndescription: {d}\ntools:\n  - read_file\n  - run_command\nsubagent: true\nmodel: pro",
            "name: reviewer\ndescription: {d}\ntools: [read_file, run_command]\nmodel: pro",
        )
    },
    Case {
        tools: Some(["read", "grep"]),
        model: Some("sonnet"),
        colour: Some("purple"),
        ..case(
            "auggie",
            "name: reviewer\ndescription: {d}\ntools: read, grep\nmodel: sonnet\ncolor: purple",
            "description: {d}\ntools: [read, grep]\nmodel: sonnet\ncolor: purple",
        )
    },
    Case {
        tools: Some(["Read", "ToolSearch"]),
        model: Some("inherit"),
        ..case(
            "codebuddy-code",
            "name: reviewer\ndescription: {d}\ntools: Read, ToolSearch\nmodel: inherit",
            "name: reviewer\ndescription: {d}\ntools: [Read, ToolSearch]\nmodel: inherit",
        )
    },
    Case {
        model: Some("inherit"),
        ..case(
            "cursor",
            "name: reviewer\ndescription: {d}\nmodel: inherit\nreadonly: true",
            "description: {d}\nmodel: inherit",
        )
    },
    Case {
        tools: Some(["read_file", "grep_search"]),
        model: Some("inherit"),
        ..case(
            "gemini",
            "name: reviewer\ndescription: {d}\nkind: local\ntools:\n  - read_file\n  - grep_search\nmodel: inherit\nmax_turns: 10",
            "name: reviewer\ndescription: {d}\ntools: [read_file, grep_search]\nmodel: inherit",
        )
    },
    Case {
        tools: Some(["search_tool", "Read"]),
        model: Some("inherit"),
        colour: Some("blue"),
        ..case(
            "grok-build",
            "name: reviewer\ndescription: {d}\ntools: search_tool, Read\nmodel: inherit\ncolor: blue\nmcpInheritance:\n  except:\n    - internal",
            "name: reviewer\ndescription: {d}\ntools: [search_tool, Read]\nmodel: inherit\ncolor: blue",
        )
    },
    Case {
        model: Some("anthropic/claude-sonnet-5-5"),
        colour: Some("#ff5733"),
        ..case(
            "kilo",
            "description: {d}\nmode: subagent\nmodel: anthropic/claude-sonnet-5-5\ncolor: \"#ff5733\"\npermission:\n  edit: deny",
            "description: {d}\nmodel: anthropic/claude-sonnet-5-5\ncolor: \"#ff5733\"\nmode: subagent",
        )
    },
    Case {
        tools: Some(["Read", "Grep"]),
        ..case(
            "kimi-code",
            "name: reviewer\ndescription: {d}\noverride: false\ntools:\n  - Read\n  - Grep",
            "description: {d}\ntools: [Read, Grep]",
        )
    },
    Case {
        tools: Some(["read", "shell"]),
        model: Some("claude-sonnet-4.6"),
        ..case(
            "kiro",
            "name: reviewer\ndescription: {d}\nmodel: claude-sonnet-4.6\ntools: [\"read\", \"shell\"]\nincludePowers: false",
            "description: {d}\ntools: [read, shell]\nmodel: claude-sonnet-4.6",
        )
    },
    Case {
        tools: Some(["read_file", "skill"]),
        model: Some("mistral-large-4-0"),
        ..case(
            "mistral-vibe",
            "agent_type = \"subagent\"\ndisplay_name = \"Review\"\ndescription = \"{d}\"\nenabled_tools = [\"read_file\", \"skill\"]\nactive_model = \"mistral-large-4-0\"",
            "description = \"{d}\"\nenabled_tools = [\"read_file\", \"skill\"]\nactive_model = \"mistral-large-4-0\"\nagent_type = \"subagent\"",
        )
    },
    Case {
        model: Some("muse-ember-1.1"),
        ..case(
            "muse-code",
            "name: reviewer\ndescription: {d}\nmodel: muse-ember-1.1\neffort: medium",
            "name: reviewer\ndescription: {d}\nmodel: muse-ember-1.1",
        )
    },
    Case {
        tools: Some(["read", "grep"]),
        model: Some("@review"),
        ..case(
            "omp",
            "name: reviewer\ndescription: {d}\ntools: read, grep\nmodel: \"@review\"",
            "name: reviewer\ndescription: {d}\ntools: [read, grep]\nmodel: \"@review\"",
        )
    },
    Case {
        tools: Some(["Read", "Grep"]),
        model: Some("inherit"),
        colour: Some("cyan"),
        ..case(
            "qoder",
            "name: reviewer\ndescription: {d}\ntools: [Read, Grep]\ndisallowedTools: [Write]\nmodel: inherit\ncolor: cyan",
            "name: reviewer\ndescription: {d}\ntools: [Read, Grep]\nmodel: inherit\ncolor: cyan",
        )
    },
    Case {
        tools: Some(["read_file", "glob"]),
        model: Some("inherit"),
        colour: Some("cyan"),
        ..case(
            "qwen-code",
            "name: reviewer\ndescription: {d}\nmodel: inherit\ncolor: cyan\ntools:\n  - read_file\n  - glob",
            "name: reviewer\ndescription: {d}\ntools: [read_file, glob]\nmodel: inherit\ncolor: cyan",
        )
    },
];

/// As xm_plugins does it (agent_roles.rs), which keeps it for itself.
fn rules(its: &AgentRolesContribution) -> RoleRules {
    RoleRules {
        format: match its.format {
            AgentRoleFormat::Markdown => RoleFormat::Markdown,
            AgentRoleFormat::Toml => RoleFormat::Toml,
        },
        user: its.user.clone(),
        user_variables: crate::variables(its.user.as_ref(), its.user_variables.as_ref()),
        project: its.project.clone(),
        has_subfolders: its.subfolders,
        id: match its.id {
            AgentRoleId::Name => RoleId::Name,
            AgentRoleId::Path => RoleId::Path,
            AgentRoleId::NameOrPath => RoleId::NameOrPath,
        },
        name_key: its.keys.name.clone(),
        instructions_key: its.keys.instructions.clone(),
        keys: Default::default(),
        new: its.new.clone().into_iter().collect(),
        path_separator: its.path_separator.clone(),
        endings: its.endings.clone(),
        is_user_first: its.first == AgentRoleOwner::User,
        session_option: its.session_option.clone(),
    }
}

/// A whole file with `head` before the instructions.
fn whole(head: &str, format: RoleFormat) -> String {
    let head = head.replace("{d}", DESCRIPTION);
    match (format, head.contains("agent_type")) {
        (RoleFormat::Markdown, _) => format!("---\n{head}\n---\n{WORK}"),
        (RoleFormat::Toml, true) => format!("{head}\ninstructions = \"\"\"\n{WORK}\"\"\"\n"),
        (RoleFormat::Toml, false) => {
            format!("{head}\ndeveloper_instructions = \"\"\"\n{WORK}\"\"\"\n")
        }
    }
}

/// A folder that goes with the test.
pub(crate) struct Folder(pub(crate) PathBuf);

impl Folder {
    pub(crate) fn new(name: &str) -> Self {
        let path = env::temp_dir().join(format!("xmide-agents-check-{name}-{}", process::id()));
        fs::create_dir_all(&path).unwrap();
        Self(path.canonicalize().unwrap())
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(crate) fn put(folder: &Path, name: &str, text: &str) {
    fs::create_dir_all(folder).unwrap();
    fs::write(folder.join(name), text).unwrap();
}

/// The names in a list or in a text with commas.
fn names(value: &RoleValue) -> Vec<&str> {
    fn text(it: &RoleValue) -> &str {
        match it {
            RoleValue::Text(text) => text,
            other => panic!("{other:?}"),
        }
    }
    match value {
        RoleValue::List(items) => items.iter().map(text).collect(),
        value => text(value).split(',').map(str::trim).collect(),
    }
}

#[test]
fn a_role_of_each_agent_is_read_and_made_in_the_form_its_maker_shows() {
    let plugin = crate::loaded();
    let agents = plugin.manifest().agents.iter();
    let agents: Vec<_> = agents.filter(|it| it.roles.is_some()).collect();
    let mut with: Vec<_> = agents.iter().map(|it| it.id.as_str()).collect();
    let mut tried: Vec<_> = CASES.iter().map(|it| it.agent).collect();
    with.sort_unstable();
    tried.sort_unstable();
    assert_eq!(tried, with);

    let all = Folder::new("roles");
    for case in CASES {
        let agent = case.agent;
        let its = agents.iter().find(|it| it.id == agent).unwrap();
        let its = its.roles.as_ref().unwrap();
        let rules = rules(its);
        let (home, root) = (
            all.0.join(agent).join("home"),
            all.0.join(agent).join("project"),
        );
        let ending = &its.endings[0];
        let mark = |text: &str| RoleValue::Text(text.into());
        // Each part, by the key that the agent has for it. One without the key has no such part.
        let tools = case.tools.map(|it| it.map(mark).to_vec());
        let parts = [
            (&its.keys.description, Some(mark(DESCRIPTION))),
            (&its.keys.tools, tools.map(RoleValue::List)),
            (&its.keys.model, case.model.map(mark)),
            (&its.keys.colour, case.colour.map(mark)),
        ];
        let parts = parts.into_iter().filter_map(|(key, value)| {
            assert!(key.is_some() || value.is_none(), "{agent}: {value:?}");
            Some((key.clone()?, value?))
        });
        let parts: Vec<(String, RoleValue)> = parts.collect();

        // As the documentation shows it, in every folder.
        let shown = whole(case.shown, rules.format);
        let folders = its.project.iter().map(|it| root.join(it));
        for folder in folders.chain(its.user.iter().map(|it| home.join(it))) {
            put(&folder, &format!("reviewer{ending}"), &shown);
        }
        let look = || {
            let user = rules.user_folder(Some(&home), &Ok(Default::default()));
            RoleList::look(&rules, user, std::slice::from_ref(&root), None)
        };
        let list = look();
        let roles = list.of_root(Some(&root));
        assert_eq!(
            roles.len(),
            its.project.len() + usize::from(its.user.is_some())
        );
        for (folder, role, used) in roles {
            assert_eq!(role.problem, None, "{agent}: {}", role.path.display());
            assert_eq!(role.id.as_deref(), Some("reviewer"), "{agent}");
            let file = role.file.as_ref().unwrap();
            for (key, value) in &parts {
                let read = file.value(key).unwrap_or_else(|| panic!("{agent}: {key}"));
                assert_eq!(names(read), names(value), "{agent}: {key}");
            }
            // One of them is used: that of the owner and the folder that go first.
            let is_first = match &folder.root {
                None => rules.is_user_first,
                Some(root) => !rules.is_user_first && folder.path == root.join(&its.project[0]),
            };
            assert_eq!(used == Some(RoleUse::Used), is_first, "{agent}: {used:?}");
        }

        // A new one, from the same parts.
        let new = rules.new_role("second", &parts, WORK).unwrap();
        for folder in list
            .folders
            .iter()
            .filter(|it| it.root.is_none() || it.path == root.join(&its.project[0]))
        {
            let path = rules.create(folder, "second", &new).unwrap();
            assert_eq!(path, folder.path.join(format!("second{ending}")));
            let made = whole(case.made, rules.format).replace("reviewer", "second");
            assert_eq!(fs::read_to_string(&path).unwrap(), made, "{agent}");
        }
        let list = look();
        let mut second = list.of_root(Some(&root)).into_iter();
        let (_, second, _) = second
            .find(|it| it.1.id.as_deref() == Some("second"))
            .unwrap();
        assert_eq!(second.file.as_deref(), Some(&new), "{agent}");

        // What the manifest says of a list of tools with nothing in it is said of [], so that has to
        // be what xmide writes, and not a key with nothing after it.
        if its.empty_tools.is_some() {
            let key = its.keys.tools.clone().unwrap();
            let line = match rules.format {
                RoleFormat::Markdown => format!("\n{key}: []\n"),
                RoleFormat::Toml => format!("\n{key} = []\n"),
            };
            let parts = [
                (its.keys.description.clone().unwrap(), mark(DESCRIPTION)),
                (key, RoleValue::List(Vec::new())),
            ];
            let new = rules.new_role("third", &parts, WORK).unwrap();
            let folder = list.folders.iter().find(|it| it.root.is_none()).unwrap();
            let path = rules.create(folder, "third", &new).unwrap();
            let text = fs::read_to_string(&path).unwrap();
            assert!(text.contains(&line), "{agent}: {text}");
        }
    }
}
