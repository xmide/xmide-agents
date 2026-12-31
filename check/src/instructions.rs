//! That the code of xmide takes, of the files with instructions, those that the pages of the makers
//! say, by the keys of the manifest. The files are ours, in a folder of the test: nothing of the
//! user is looked at, and no agent is started.

use std::path::{Path, PathBuf};

use xm_agents::{InstructionList, InstructionRule, InstructionRules, InstructionState};

use crate::roles::{Folder, put};

/// An agent, the files that are there, and those of them that it does not take. Those of the user
/// are in `home`, or in `moved`, where the agent's variable leads.
type Case = (
    &'static str,
    &'static [&'static str],
    &'static [&'static str],
);

const CASES: &[Case] = &[
    (
        "auggie",
        &["site/AGENTS.md", "site/CLAUDE.md"],
        &["site/CLAUDE.md"],
    ),
    ("auggie", &["site/CLAUDE.md"], &[]),
    (
        "claude",
        &[
            "home/.claude/CLAUDE.md",
            "site/.claude/CLAUDE.md",
            "site/CLAUDE.local.md",
            "site/AGENTS.md",
        ],
        &["site/AGENTS.md"],
    ),
    // That of the user keeps it from nothing of the project.
    (
        "claude",
        &[
            "home/.claude/CLAUDE.md",
            "site/AGENTS.md",
            "site/.claude/AGENTS.md",
        ],
        &[],
    ),
    ("claude", &["moved/CLAUDE.md"], &[]),
    ("codebuddy-code", &["home/.codebuddy/CODEBUDDY.md"], &[]),
    (
        "codex",
        &[
            "home/.codex/AGENTS.override.md",
            "home/.codex/AGENTS.md",
            "site/AGENTS.md",
        ],
        &["home/.codex/AGENTS.md"],
    ),
    (
        "codex",
        &[
            "moved/AGENTS.md",
            "site/AGENTS.override.md",
            "site/AGENTS.md",
        ],
        &["site/AGENTS.md"],
    ),
    ("gemini", &["home/.gemini/GEMINI.md", "site/GEMINI.md"], &[]),
    (
        "antigravity",
        &[
            "home/.gemini/AGENTS.md",
            "home/.gemini/config/GEMINI.md",
            "site/AGENTS.md",
            "site/GEMINI.md",
            "site/.agents/AGENTS.md",
        ],
        &[],
    ),
    (
        "grok-build",
        &[
            "home/.grok/AGENTS.md",
            "home/.grok/CLAUDE.md",
            "home/.claude/CLAUDE.md",
            "site/AGENTS.md",
            "site/CLAUDE.md",
            "site/.claude/CLAUDE.md",
        ],
        &[],
    ),
    (
        "grok-build",
        &["home/.claude/CLAUDE.md", "site/AGENT.md"],
        &[],
    ),
    // Its variable moves its own and not that of Claude.
    (
        "grok-build",
        &[
            "moved/AGENTS.md",
            "moved/CLAUDE.md",
            "home/.claude/CLAUDE.md",
        ],
        &[],
    ),
    (
        "kilo",
        &["home/.claude/CLAUDE.md", "site/AGENTS.md", "site/CLAUDE.md"],
        &["site/CLAUDE.md"],
    ),
    (
        "kilo",
        &[
            "moved/AGENTS.md",
            "home/.claude/CLAUDE.md",
            "site/CLAUDE.md",
        ],
        &["home/.claude/CLAUDE.md"],
    ),
    (
        "kilo",
        &["site/CLAUDE.md", "site/CONTEXT.md"],
        &["site/CONTEXT.md"],
    ),
    ("kilo", &["site/CONTEXT.md"], &[]),
    (
        "kimi-code",
        &[
            "home/.kimi-code/AGENTS.md",
            "home/.agents/AGENTS.md",
            "site/.kimi-code/AGENTS.md",
            "site/AGENTS.md",
        ],
        &[],
    ),
    // Its variable does not move the second one.
    (
        "kimi-code",
        &["moved/AGENTS.md", "home/.agents/AGENTS.md"],
        &[],
    ),
    (
        "kiro",
        &[
            "home/.kiro/steering/AGENTS.md",
            "site/AGENTS.md",
            "site/.kiro/steering/tech.md",
        ],
        &[],
    ),
    (
        "mistral-vibe",
        &["home/.vibe/AGENTS.md", "site/AGENTS.md"],
        &[],
    ),
    ("mistral-vibe", &["moved/AGENTS.md"], &[]),
    (
        "muse-code",
        &["site/AGENTS.md", "site/CLAUDE.md"],
        &["site/CLAUDE.md"],
    ),
    (
        "muse-code",
        &[
            "site/CLAUDE.md",
            "site/.agents/AGENTS.md",
            "site/.claude/CLAUDE.md",
        ],
        &["site/.agents/AGENTS.md", "site/.claude/CLAUDE.md"],
    ),
    (
        "muse-code",
        &["site/.agents/AGENTS.md", "site/.claude/CLAUDE.md"],
        &["site/.claude/CLAUDE.md"],
    ),
    ("muse-code", &["site/.claude/CLAUDE.md"], &[]),
    (
        "omp",
        &["home/.omp/agent/AGENTS.md", "home/.agent/AGENTS.md"],
        &["home/.agent/AGENTS.md"],
    ),
    (
        "omp",
        &["home/.agent/AGENTS.md", "home/.agents/AGENTS.md"],
        &["home/.agents/AGENTS.md"],
    ),
    ("omp", &["home/.agents/AGENTS.md"], &[]),
    (
        "omp",
        &[
            "site/.omp/AGENTS.md",
            "site/.claude/CLAUDE.md",
            "site/AGENTS.md",
        ],
        &["site/.claude/CLAUDE.md", "site/AGENTS.md"],
    ),
    (
        "omp",
        &[
            "site/.claude/CLAUDE.md",
            "site/.agent/AGENTS.md",
            "site/AGENTS.md",
        ],
        &["site/.agent/AGENTS.md", "site/AGENTS.md"],
    ),
    (
        "omp",
        &[
            "site/.agent/AGENTS.md",
            "site/.agents/AGENTS.md",
            "site/AGENTS.md",
        ],
        &["site/.agents/AGENTS.md", "site/AGENTS.md"],
    ),
    (
        "omp",
        &["site/.agents/AGENTS.md", "site/AGENTS.md"],
        &["site/AGENTS.md"],
    ),
    (
        "omp",
        &["site/AGENTS.md", "site/CLAUDE.md"],
        &["site/CLAUDE.md"],
    ),
    // Its variable does not move the second one.
    (
        "omp",
        &["moved/AGENTS.md", "home/.agent/AGENTS.md"],
        &["home/.agent/AGENTS.md"],
    ),
    (
        "opencode",
        &["home/.claude/CLAUDE.md", "site/AGENTS.md", "site/CLAUDE.md"],
        &["site/CLAUDE.md"],
    ),
    // Its variable does not move the file of Claude.
    (
        "opencode",
        &[
            "moved/AGENTS.md",
            "home/.claude/CLAUDE.md",
            "site/CLAUDE.md",
        ],
        &["home/.claude/CLAUDE.md"],
    ),
    (
        "qoder",
        &[
            "home/.qoder/AGENTS.md",
            "site/AGENTS.md",
            "site/AGENTS.local.md",
        ],
        &[],
    ),
    ("qoder", &["moved/AGENTS.md"], &[]),
    (
        "qwen-code",
        &[
            "home/.qwen/QWEN.md",
            "home/.qwen/AGENTS.md",
            "site/QWEN.md",
            "site/AGENTS.md",
            "site/.qwen/QWEN.local.md",
        ],
        &[],
    ),
    ("qwen-code", &["moved/QWEN.md"], &[]),
];

#[test]
fn the_files_that_an_agent_takes_are_those_its_maker_says() {
    let plugin = crate::loaded();
    let agents = plugin.manifest().agents.iter();
    let agents: Vec<_> = agents.filter(|it| it.instructions.is_some()).collect();
    let with: Vec<_> = agents.iter().map(|it| it.id.as_str()).collect();
    let mut tried: Vec<_> = CASES.iter().map(|it| it.0).collect();
    tried.dedup();
    assert_eq!(tried, with);

    let all = Folder::new("instructions");
    for (at, (agent, there, not_taken)) in CASES.iter().enumerate() {
        let its = agents.iter().find(|it| it.id == *agent).unwrap();
        let its = its.instructions.clone().unwrap();
        let rules = InstructionRules {
            reads_first: its.reads_first,
            user_variables: crate::variables(its.user.first(), its.user_variables.as_ref()),
            user: its.user,
            user_fallback: its.user_fallback,
            project: its.project,
            project_fallback: its.project_fallback,
        };
        let folder = all.0.join(at.to_string());
        put(&folder.join("site"), "readme.txt", "x");
        for file in *there {
            let path = folder.join(file);
            let name = path.file_name().unwrap().to_str().unwrap();
            put(path.parent().unwrap(), name, "Be kind.\n");
        }
        let set = crate::set(&rules.user_variables, folder.join("moved"));
        let home = folder.join("home");
        let roots = [folder.join("site")];
        let list = InstructionList::look(&rules, Some(&home), &set, &roots);

        let files = list.places.iter().flat_map(|it| &it.files);
        let files = files.filter(|it| it.state != InstructionState::NotThere);
        let said = |path: &Path| path.strip_prefix(&folder).unwrap().to_path_buf();
        let (counts, rest): (Vec<_>, Vec<_>) =
            files.partition(|it| it.rule == Some(InstructionRule::Counts));
        let sorted = |files: Vec<PathBuf>| {
            let mut files = files;
            files.sort();
            files
        };
        let found = |files: Vec<&xm_agents::InstructionFile>| {
            sorted(files.iter().map(|it| said(&it.path)).collect())
        };
        for file in &rest {
            let is_beside = matches!(file.rule, Some(InstructionRule::NotBeside(_)));
            assert!(is_beside, "{agent}: {file:?}");
        }
        let taken = there.iter().filter(|it| !not_taken.contains(it));
        assert_eq!(
            found(counts),
            sorted(taken.map(PathBuf::from).collect()),
            "{agent}, {at}"
        );
        assert_eq!(
            found(rest),
            sorted(not_taken.iter().map(PathBuf::from).collect()),
            "{agent}, {at}"
        );
    }
}
