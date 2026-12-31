//! That the IDE takes the catalog: its manifest is read and its icons are drawn, by the code
//! that does it in xmide. What is in the catalog is checked by `test_update.py`.
#![cfg(test)]

mod instructions;
mod roles;
mod skills;

use std::path::{Path, PathBuf};

use xm_agents::{SetVariables, UserVariables};
use xm_plugin_api::AgentUserVariables;
use xm_plugin_host::{HostHandler, LogLevel, MessageLevel, PluginHost, view::Patch};

/// A plugin without code asks for nothing.
struct Nobody;

impl HostHandler for Nobody {
    fn log(&mut self, _: &str, _: LogLevel, message: &str) {
        panic!("{message}");
    }

    fn show_message(&mut self, _: &str, _: MessageLevel, message: &str) {
        panic!("{message}");
    }

    fn update_view(&mut self, _: &str, view: &str, _: Vec<Patch>) {
        panic!("{view}");
    }
}

/// The plugin, loaded as xmide does.
fn loaded() -> xm_plugin_host::Plugin {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
    let plugin = PluginHost::new().load(folder, Box::new(Nobody));
    plugin.unwrap_or_else(|error| panic!("{error}"))
}

/// What moves the files of the user, of which this is the `first`. As xm_plugins does it (agent_roles.rs),
/// which keeps it for itself.
fn variables(first: Option<&String>, its: Option<&AgentUserVariables>) -> UserVariables {
    match (its, first) {
        (Some(AgentUserVariables::First(name)), Some(first)) => UserVariables::beside(first, name),
        (Some(AgentUserVariables::Folders(all)), _) => UserVariables::new(all.clone()),
        _ => UserVariables::default(),
    }
}

/// All of `its` lead to the folder `moved`, if there is one.
fn set(its: &UserVariables, moved: PathBuf) -> SetVariables {
    let names = its.names().filter(|_| moved.is_dir());
    Ok(names
        .map(|it| (it.into(), moved.clone().into_os_string()))
        .collect())
}

#[test]
fn the_ide_loads_the_catalog_with_all_its_icons() {
    let plugin = loaded();
    let manifest = plugin.manifest();
    assert_eq!(manifest.id, "xmide.agents");
    assert!(manifest.entry.is_none());
    let agents: Vec<_> = manifest.agents.iter().map(|it| it.id.as_str()).collect();
    assert!(agents.contains(&"claude"), "{agents:?}");
    // What xmide opens in a terminal: the agent's command, unless `terminal` says another.
    let its = |id| manifest.agents.iter().find(|it| it.id == id).unwrap();
    let opens = |id| {
        let interface = its(id).own_interface.as_ref().unwrap();
        let program = interface.program.as_ref().unwrap_or(&its(id).program);
        [std::slice::from_ref(program), interface.args.as_slice()].concat()
    };
    for (id, command) in [
        ("claude", vec!["claude"]),
        ("codex", vec!["codex"]),
        ("opencode", vec!["opencode"]),
        ("bob", vec!["bob", "chat"]),
        ("crow-cli", vec!["crow-cli", "run", "-i"]),
        ("fast-agent", vec!["fast-agent", "go"]),
        ("mistral-vibe", vec!["vibe"]),
        ("pi", vec!["pi"]),
    ] {
        assert_eq!(opens(id), command, "{id}");
    }
    // And with a chat there is: the arguments of `terminal-resume` in place of those.
    let goes_on = |id| {
        let interface = its(id).own_interface.as_ref().unwrap();
        interface.resume.as_ref().map(|args| args.join(" "))
    };
    for (id, args) in [
        ("claude", Some("--resume {id}")),
        ("codex", Some("resume {id}")),
        ("opencode", Some("--standalone --session {id}")),
        ("fast-agent", Some("go --resume {id}")),
        ("pi", Some("--session {id}")),
        ("bob", None),
    ] {
        assert_eq!(goes_on(id).as_deref(), args, "{id}");
    }
    for (id, can) in [
        ("claude", Some(true)),
        ("opencode", Some(false)),
        ("grok-build", None),
    ] {
        assert_eq!(its(id).connector_sign_in, can, "{id}");
    }
    for (id, reads) in [("claude", Some(true)), ("codex", Some(false)), ("pi", None)] {
        assert_eq!(its(id).reads_mcp_json, reads, "{id}");
    }
    // What is said before an agent is installed, and how it is updated.
    let said = its("claude").unasked.as_ref().unwrap();
    assert!(said.starts_with("Begins in its mode Auto "), "{said}");
    assert_eq!(its("auggie").unasked, None);
    for (id, npm, run, blocked_by) in [
        (
            "claude",
            "@anthropic-ai/claude-code",
            "update",
            Some("DISABLE_UPDATES"),
        ),
        ("opencode", "@opencode/cli", "upgrade", None),
        ("cline", "cline", "", None),
    ] {
        let updates = its(id).updates.as_ref().unwrap();
        assert_eq!((&*updates.npm, &*updates.channel), (npm, "latest"), "{id}");
        assert_eq!(updates.run.join(" "), run, "{id}");
        assert_eq!(updates.blocked_by.as_deref(), blocked_by, "{id}");
    }
    assert_eq!(its("goose").updates, None);
    let without = manifest
        .agents
        .iter()
        .filter(|it| it.own_interface.is_none());
    let without: Vec<_> = without.map(|it| it.id.as_str()).collect();
    let none = [
        "corust-agent",
        "deepagents",
        "deepseek",
        "glm-acp-agent",
        "harn",
    ];
    assert_eq!(without, none);
    let drawn: Vec<_> = plugin
        .agent_icons()
        .iter()
        .map(|it| it.0.as_str())
        .collect();
    assert_eq!(drawn, agents);

    // An icon the renderer understood nothing of is an empty square, and not an error.
    for (agent, icon) in plugin.agent_icons() {
        for (theme, picture) in [("light", &icon.light), ("dark", &icon.dark)] {
            let seen = picture
                .rgba
                .chunks(4)
                .filter(|pixel| pixel[3] > 128)
                .count();
            let all = (picture.size * picture.size) as usize;
            assert!(seen > all / 20, "{agent}, {theme}: {seen} of {all} pixels");
        }
    }
}
