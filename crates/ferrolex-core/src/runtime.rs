//! Compiling IR into a runnable lexer, and running it.
//!
//! [`CompiledLexer::get_tokens_unprocessed`] reproduces
//! `RegexLexer.get_tokens_unprocessed`: at each position, try the current
//! state's rules in order with `pattern.match(text, pos)`; the first match
//! wins; run its action, apply its transition, advance to `m.end()`. If no rule
//! matches, defer to [`crate::error_recovery`].
//!
//! [`CompiledLexer::get_tokens`] reproduces `Lexer.get_tokens`, including the
//! input preprocessing in [`preprocess`] (newline normalisation, `stripnl`,
//! `stripall`, `tabsize`, `ensurenl`).
//!
//! Anything that cannot be reproduced exactly returns
//! [`RuntimeError::Fallback`], and the caller re-runs the input through Pygments.

use std::fmt;

use ferrolex_regex::Regex;

use crate::actions::{Action, LexerResolver};
use crate::ir::LexerIr;
use crate::state::{StateId, Transition};
use crate::token::Token;

/// Options accepted by every Pygments lexer, with Pygments' defaults.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LexerOptions {
    /// Strip leading and trailing newlines (default `true`).
    pub stripnl: bool,
    /// Strip all leading and trailing whitespace (default `false`).
    pub stripall: bool,
    /// Ensure the input ends with a newline (default `true`).
    pub ensurenl: bool,
    /// If non-zero, expand tabs to this width (default `0`).
    pub tabsize: usize,
}

impl Default for LexerOptions {
    fn default() -> Self {
        LexerOptions {
            stripnl: true,
            stripall: false,
            ensurenl: true,
            tabsize: 0,
        }
    }
}

/// One compiled rule.
#[derive(Debug, Clone)]
pub struct CompiledRule {
    /// The rule's regex, compiled with the lexer's flags.
    pub regex: Regex,
    /// What to emit; `None` emits nothing.
    pub action: Option<Action>,
    /// State change; `None` keeps the current state.
    pub transition: Option<Transition>,
}

/// One compiled state.
#[derive(Debug, Clone)]
pub struct CompiledState {
    /// State name as in Pygments.
    pub name: String,
    /// Rules, in order.
    pub rules: Vec<CompiledRule>,
}

/// A lexer ready to run.
#[derive(Debug, Clone)]
pub struct CompiledLexer {
    /// `lexer.name`.
    pub name: String,
    /// `lexer.aliases`.
    pub aliases: Vec<String>,
    states: Vec<CompiledState>,
    root: StateId,
}

/// Why an IR lexer could not be compiled.
#[derive(Debug, Clone, PartialEq)]
pub enum CompileError {
    /// The IR says `fallback`; the reasons are copied from it.
    NotNative(Vec<String>),
    /// A transition names a state that does not exist.
    UnknownState(String),
    /// A pattern failed to compile (syntax error or unsupported feature).
    Regex(ferrolex_regex::Error),
}

/// Why tokenization stopped.
#[derive(Debug, Clone, PartialEq)]
pub enum RuntimeError {
    /// The regex VM gave up (step budget). Re-run through Pygments.
    Regex(ferrolex_regex::vm::ExecError),
    /// Some construct cannot be reproduced exactly. Re-run through Pygments.
    Fallback(String),
}

impl fmt::Display for CompileError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            CompileError::NotNative(reasons) => write!(f, "not native: {}", reasons.join("; ")),
            CompileError::UnknownState(name) => write!(f, "unknown state {name:?}"),
            CompileError::Regex(err) => write!(f, "regex error: {err}"),
        }
    }
}

impl std::error::Error for CompileError {}

impl fmt::Display for RuntimeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            RuntimeError::Regex(err) => write!(f, "regex execution failed: {err}"),
            RuntimeError::Fallback(reason) => write!(f, "fallback required: {reason}"),
        }
    }
}

impl std::error::Error for RuntimeError {}

impl CompiledLexer {
    /// Compile an IR lexer. Refuses anything not marked `native`.
    pub fn from_ir(ir: &LexerIr) -> Result<CompiledLexer, CompileError> {
        todo!("session 5")
    }

    /// Look up a state by name.
    pub fn state_id(&self, name: &str) -> Option<StateId> {
        todo!("session 5")
    }

    /// `lexer.get_tokens_unprocessed(text, stack)`: `(byte offset, token)` pairs.
    pub fn get_tokens_unprocessed(
        &self,
        text: &str,
        stack: Option<&[String]>,
        resolver: &dyn LexerResolver,
    ) -> Result<Vec<(usize, Token)>, RuntimeError> {
        todo!("session 5")
    }

    /// `list(lexer.get_tokens(text))`: preprocessing, then tokens without offsets.
    pub fn get_tokens(
        &self,
        text: &str,
        options: &LexerOptions,
        resolver: &dyn LexerResolver,
    ) -> Result<Vec<Token>, RuntimeError> {
        todo!("session 5")
    }
}

/// The input preprocessing of `Lexer.get_tokens` for `str` input.
pub fn preprocess(text: &str, options: &LexerOptions) -> String {
    todo!("session 5")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_options_match_pygments() {
        let options = LexerOptions::default();
        assert!(options.stripnl);
        assert!(!options.stripall);
        assert!(options.ensurenl);
        assert_eq!(options.tabsize, 0);
    }

    #[test]
    #[ignore = "session 5: lexer runtime implements preprocessing"]
    fn preprocess_normalises_newlines_and_appends_one() {
        let out = preprocess("\n\na\r\nb\rc", &LexerOptions::default());
        assert_eq!(out, "a\nb\nc\n");
    }

    #[test]
    #[ignore = "session 5: lexer runtime compiles and runs IR"]
    fn example_ir_compiles() {
        let json = include_str!("../../../ir/example.json");
        let ir = LexerIr::from_json(json).unwrap();
        let lexer = CompiledLexer::from_ir(&ir).unwrap();
        assert!(lexer.state_id("value").is_some());
    }
}
