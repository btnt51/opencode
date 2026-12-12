use serde_json::{json, Value};
use std::fs;
use std::path::{Path, PathBuf};

pub(super) struct Profile {
    root: PathBuf,
    canonical_root: PathBuf,
}

impl Profile {
    pub fn load(path: &str, directory: &str) -> super::Result<Self> {
        if !Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let value: Value =
            serde_json::from_slice(&fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        if value != json!({"enabled":true}) {
            return Err("INVALID_ARGUMENTS");
        }
        Ok(Self {
            root: super::write::normalize(Path::new(directory)),
            canonical_root: fs::canonicalize(directory).map_err(|_| "INVALID_ARGUMENTS")?,
        })
    }

    pub fn permits(&self, path: &Path) -> bool {
        if !path.starts_with(&self.root) {
            return false;
        }
        for ancestor in path.ancestors() {
            match fs::symlink_metadata(ancestor) {
                Ok(_) => {
                    // An existing dangling link must fail resolution rather than be
                    // treated as a missing parent that write may create through.
                    return fs::canonicalize(ancestor)
                        .is_ok_and(|resolved| resolved.starts_with(&self.canonical_root));
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(_) => return false,
            }
        }
        false
    }
}
