//! The JSON intermediate representation (IR) of a Pygments lexer.
//!
//! `tools/extract_lexers.py` imports Pygments, lets it process each lexer's
//! `tokens` table (which expands `words()`, `include()`, `inherit`, `combined()`
//! and `default()`), and writes the result as one JSON file per lexer. This
//! module is the Rust side of that contract. See `ir/README.md` for the schema
//! and `ir/example.json` for a complete example.
//!
//! Anything the extractor cannot express faithfully (callbacks, custom
//! `get_tokens_unprocessed`, unknown action types, ...) is recorded as
//! [`ActionIr::Unsupported`] and the lexer's [`Status`] is `Fallback`, with a
//! human-readable reason.

use std::collections::BTreeMap;
use std::fmt;

use serde::{Deserialize, Serialize};

use crate::token::TokenType;

/// Version of the IR schema. Bump on any incompatible change.
pub const SCHEMA_VERSION: u32 = 1;

/// One lexer.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LexerIr {
    /// Must equal [`SCHEMA_VERSION`].
    pub schema_version: u32,
    /// Where this IR came from.
    pub source: SourceInfo,
    /// `lexer.name`.
    pub name: String,
    /// `lexer.aliases`.
    pub aliases: Vec<String>,
    /// `lexer.filenames`.
    pub filenames: Vec<String>,
    /// `lexer.mimetypes`.
    pub mimetypes: Vec<String>,
    /// `lexer.flags`, as Python `re` flag bits.
    pub flags: u32,
    /// Whether ferrolex may run this lexer natively.
    pub status: Status,
    /// Why the lexer is `Fallback` (empty when `Native`).
    #[serde(default)]
    pub fallback_reasons: Vec<String>,
    /// State name -> ordered rules. Must contain `"root"`.
    pub states: BTreeMap<String, Vec<RuleIr>>,
}

/// Provenance of an IR file. Fixtures are only valid against the same versions.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SourceInfo {
    /// `pygments.__version__` at extraction time.
    pub pygments_version: String,
    /// `platform.python_version()` at extraction time.
    pub python_version: String,
    /// Fully qualified class, e.g. `pygments.lexers.python.PythonLexer`.
    pub class_path: String,
}

/// Native or fallback.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    /// Proven equivalent on the corpus and fuzz campaign; ferrolex runs it.
    Native,
    /// Not proven equivalent; always delegated to Pygments.
    Fallback,
}

/// One rule in a state, in Pygments' order (first match wins).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum RuleIr {
    /// `(regex, action, new_state)`.
    Match {
        /// Regex source, matched with `pattern.match(text, pos)`.
        pattern: String,
        /// What to emit; `None` emits nothing.
        #[serde(default)]
        action: Option<ActionIr>,
        /// State change after the match.
        #[serde(default)]
        transition: Option<TransitionIr>,
    },
    /// `default(new_state)`: match the empty string, emit nothing, change state.
    Default {
        /// State change.
        transition: TransitionIr,
    },
    /// `include("state")`. Normally already expanded by Pygments; allowed for hand-written IR.
    Include {
        /// Included state.
        state: String,
    },
    /// `inherit`. Normally already expanded by Pygments; allowed for hand-written IR.
    Inherit,
}

/// What a matching rule emits.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ActionIr {
    /// Emit the whole match as one token (even if the match is empty).
    Token {
        /// Token type.
        token: TokenType,
    },
    /// `bygroups(...)`: one action per group; `None` skips the group.
    #[serde(rename = "bygroups")]
    ByGroups {
        /// Per-group actions, group 1 first.
        groups: Vec<Option<ActionIr>>,
    },
    /// `using(lexer, state=..., **options)`: lex the matched text with another lexer.
    Using {
        /// Which lexer.
        target: UsingTarget,
        /// Initial state stack (`state=` argument), if given.
        #[serde(default)]
        state: Option<Vec<String>>,
        /// Extra lexer options passed to `using`.
        #[serde(default)]
        options: BTreeMap<String, serde_json::Value>,
    },
    /// Anything else (callbacks, custom callables). Forces `Status::Fallback`.
    Unsupported {
        /// `repr()` of the Python object, for diagnostics.
        repr: String,
    },
}

/// Target of `using(...)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum UsingTarget {
    /// `using(this)`: the same lexer.
    This,
    /// Another lexer, by fully qualified class path.
    Class(String),
}

/// State change after a rule matches.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum TransitionIr {
    /// Apply each entry in order: `"#pop"` pops (never below one state),
    /// `"#push"` duplicates the top state, any other string pushes that state.
    Push {
        /// Entries, applied left to right.
        states: Vec<String>,
    },
    /// `"#pop:n"`: pop `depth` states, but never empty the stack.
    Pop {
        /// Number of states to pop.
        depth: u32,
    },
}

/// Structural problem in an IR file (unknown state, missing root, bad version...).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct IrError {
    /// Description.
    pub message: String,
}

impl fmt::Display for IrError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl std::error::Error for IrError {}

impl LexerIr {
    /// Parse one IR document.
    pub fn from_json(json: &str) -> Result<LexerIr, serde_json::Error> {
        serde_json::from_str(json)
    }

    /// Serialize as pretty-printed JSON.
    pub fn to_json_pretty(&self) -> String {
        let json = serde_json::to_string_pretty(self);
        json.expect("IR values are always serializable")
    }

    /// Check structural invariants: schema version, `root` present, every
    /// referenced state exists, `Native` lexers contain no `Unsupported` actions.
    pub fn validate(&self) -> Result<(), IrError> {
        todo!("session 2")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const EXAMPLE: &str = include_str!("../../../ir/example.json");

    #[test]
    fn example_ir_deserializes() {
        let ir = LexerIr::from_json(EXAMPLE).unwrap();
        assert_eq!(ir.schema_version, SCHEMA_VERSION);
        assert_eq!(ir.status, Status::Native);
        assert!(ir.states.contains_key("root"));
        let again = LexerIr::from_json(&ir.to_json_pretty()).unwrap();
        assert_eq!(ir, again);
    }

    #[test]
    #[ignore = "session 2: lexer extraction implements IR validation"]
    fn example_ir_validates() {
        LexerIr::from_json(EXAMPLE).unwrap().validate().unwrap();
    }
}
