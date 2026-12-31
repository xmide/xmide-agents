//! That the code of xmide finds a skill in every folder that the manifest names for an agent, knows it
//! by what the agent does, and says of two with one name what the maker says. The files are ours, in a
//! folder of the test: nothing of the user is looked at, and no agent is started.

use std::path::{Path, PathBuf};
use std::slice::from_ref;

use xm_agents::{RoleId, RoleUse, SkillFirst, SkillList, SkillRules, SkillUse};
use xm_plugin_api::{AgentRoleId, AgentSkillsContribution, AgentSkillsFirst};

use crate::roles::{Folder, put};

/// What xmide says of a skill.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Is {
    Used,
    /// Another goes before.
    Hidden,
    /// The agent has another with its name too.
    Both,
    /// There is another, and which goes first is not known.
    NotKnown,
}
use Is::{Both, Hidden, NotKnown, Used};

/// An agent, and the folders where there is one skill, the same in all: those of the user in `home`, or
/// in `moved`, where the agent's variable leads.
type Case = (&'static str, &'static [(&'static str, Is)]);

/// By hand, as `catalog.toml` has it from the pages and the source of the makers.
const CASES: &[Case] = &[
    (
        "claude",
        &[
            ("home/.claude/skills", Used),
            ("site/.claude/skills", Hidden),
        ],
    ),
    (
        "claude",
        &[("moved/skills", Used), ("site/.claude/skills", Hidden)],
    ),
    // It turns round what it reads: the last one wins, and the user's.
    (
        "cline",
        &[
            ("home/.agents/skills", Used),
            ("home/.cline/skills", Hidden),
            ("site/.agents/skills", Hidden),
        ],
    ),
    (
        "codex",
        &[
            ("home/.codex/skills", Both),
            ("home/.agents/skills", Both),
            ("site/.agents/skills", Both),
        ],
    ),
    ("codex", &[("home/.agents/skills", Used)]),
    // Its variable does not move the second one.
    (
        "codex",
        &[("moved/skills", Both), ("home/.agents/skills", Both)],
    ),
    (
        "fast-agent",
        &[
            ("site/.claude/skills", Used),
            ("site/.agents/skills", Hidden),
            ("site/.fast-agent/skills", Hidden),
        ],
    ),
    // A page that names .agents too: one there of a stranger's project is not said to be the user's.
    (
        "junie",
        &[
            ("home/.junie/skills", Hidden),
            ("site/.agents/skills", Used),
        ],
    ),
    // And which of the two of one place goes first is not said.
    (
        "junie",
        &[
            ("site/.junie/skills", NotKnown),
            ("site/.agents/skills", NotKnown),
        ],
    ),
    (
        "poolside",
        &[
            ("home/.config/poolside/skills", NotKnown),
            ("site/.agents/skills", NotKnown),
        ],
    ),
    (
        "gemini",
        &[
            ("home/.agents/skills", Hidden),
            ("site/.agents/skills", Used),
            ("site/.gemini/skills", Hidden),
        ],
    ),
    // The order goes across the two, so of these it is only known which of the user's goes first.
    (
        "opencode",
        &[
            ("home/.config/opencode/skills", Used),
            ("home/.claude/skills", Hidden),
        ],
    ),
    (
        "opencode",
        &[
            ("home/.claude/skills", NotKnown),
            ("site/.claude/skills", NotKnown),
        ],
    ),
    (
        "qwen-code",
        &[
            ("moved/skills", Hidden),
            ("home/.agents/skills", Hidden),
            ("site/.agents/skills", Used),
        ],
    ),
];

/// As xm_plugins does it (agent_roles.rs), which keeps it for itself.
fn rules(its: &AgentSkillsContribution) -> SkillRules {
    SkillRules {
        user: its.user.clone(),
        user_variables: crate::variables(its.user.first(), its.user_variables.as_ref()),
        project: its.project.clone(),
        id: match its.id {
            AgentRoleId::Name => RoleId::Name,
            AgentRoleId::Path => RoleId::Path,
            AgentRoleId::NameOrPath => RoleId::NameOrPath,
        },
        first: its.first.map(|it| match it {
            AgentSkillsFirst::User => SkillFirst::User,
            AgentSkillsFirst::Project => SkillFirst::Project,
            AgentSkillsFirst::Both => SkillFirst::Both,
        }),
        is_order_known: its.is_order_known,
        others: its.others.clone(),
        command: its.command.clone(),
    }
}

fn sorted<T: Ord>(mut all: Vec<T>) -> Vec<T> {
    all.sort();
    all
}

/// The skills that xmide finds for an agent, by their files: each with its id and what is said of it.
fn found(rules: &SkillRules, folder: &Path) -> Vec<(PathBuf, String, Is)> {
    let set = crate::set(&rules.user_variables, folder.join("moved"));
    let (home, site) = (folder.join("home"), folder.join("site"));
    put(&site, "readme.txt", "x");
    let list = SkillList::look(rules, Some(&home), &set, from_ref(&site), None);
    let all = list
        .of_root(Some(&site))
        .into_iter()
        .map(|(_, skill, its)| {
            assert_eq!(skill.problem, None, "{}", skill.path.display());
            let is = match its.unwrap() {
                SkillUse::Ordered(RoleUse::Used) => Used,
                SkillUse::Ordered(RoleUse::Hidden(_)) => Hidden,
                SkillUse::Ordered(other) => panic!("{}: {other:?}", skill.path.display()),
                SkillUse::Both(_) => Both,
                SkillUse::NotKnown(_) => NotKnown,
            };
            let path = skill.path.strip_prefix(folder).unwrap().to_path_buf();
            (path, skill.id.clone().unwrap(), is)
        });
    sorted(all.collect())
}

#[test]
fn a_skill_is_found_in_every_folder_and_known_as_the_agent_does() {
    let plugin = crate::loaded();
    let all = Folder::new("skills");
    let agents = plugin.manifest().agents.iter();
    let agents: Vec<_> = agents
        .filter_map(|it| Some((&it.id, it.skills.as_ref()?)))
        .collect();
    assert_eq!(agents.len(), 42);
    for (agent, its) in agents {
        let folder = all.0.join(agent);
        let of_user = its.user.iter().map(|it| Path::new("home").join(it));
        let of_project = its.project.iter().map(|it| Path::new("site").join(it));
        let folders: Vec<_> = of_user.chain(of_project).collect();
        // One whose folder has another name than it has itself, and another for each folder.
        for (at, its) in folders.iter().enumerate() {
            let text = format!("---\nname: name-{at}\ndescription: Kind.\n---\nBe kind.\n");
            put(
                &folder.join(its).join(format!("folder-{at}")),
                "SKILL.md",
                &text,
            );
        }
        let word = match its.id {
            AgentRoleId::Path => "folder",
            AgentRoleId::Name | AgentRoleId::NameOrPath => "name",
        };
        let there = folders.iter().enumerate().map(|(at, its)| {
            let file = its.join(format!("folder-{at}")).join("SKILL.md");
            (file, format!("{word}-{at}"), Used)
        });
        let there = sorted(there.collect());
        assert_eq!(found(&rules(its), &folder), there, "{agent}");
    }
}

#[test]
fn of_two_with_one_name_it_is_said_what_the_maker_says() {
    let plugin = crate::loaded();
    let all = Folder::new("same-skills");
    for (at, (agent, there)) in CASES.iter().enumerate() {
        let folder = all.0.join(at.to_string());
        for (its, _) in *there {
            let text = "---\nname: review\ndescription: Kind.\n---\nBe kind.\n";
            put(&folder.join(its).join("review"), "SKILL.md", text);
        }
        let its = plugin.manifest().agents.iter().find(|it| it.id == *agent);
        let its = its.unwrap().skills.as_ref().unwrap();
        let there = there.iter().map(|(its, is)| {
            let file = Path::new(its).join("review").join("SKILL.md");
            (file, "review".to_owned(), *is)
        });
        let there = sorted(there.collect());
        assert_eq!(found(&rules(its), &folder), there, "{agent}, {at}");
    }
}
