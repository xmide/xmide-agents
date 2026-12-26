//! That the IDE takes the catalog: its manifest is read and its icons are drawn, by the code
//! that does it in xmide. What is in the catalog is checked by `test_update.py`.
#![cfg(test)]

use std::path::Path;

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

#[test]
fn the_ide_loads_the_catalog_with_all_its_icons() {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
    let plugin = PluginHost::new().load(folder, Box::new(Nobody));
    let plugin = plugin.unwrap_or_else(|error| panic!("{error}"));

    let manifest = plugin.manifest();
    assert_eq!(manifest.id, "xmide.agents");
    assert!(manifest.entry.is_none());
    let agents: Vec<_> = manifest.agents.iter().map(|it| it.id.as_str()).collect();
    assert!(agents.contains(&"claude"), "{agents:?}");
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
