//! Rule actions: what a matching rule emits.
//!
//! Semantics to reproduce (Pygments `lexer.py`):
//!
//! - token type: emit `(pos, ttype, m.group())`, even when the match is empty
//!   (only `bygroups` skips empty text);
//! - `bygroups`: for each group, `None` skips it; a token type is emitted only
//!   if the group text is non-empty; a callable (e.g. `using`) is called when
//!   the group participated, even with empty text;
//! - `using(other, state=...)`: lex the matched text with another lexer's
//!   `get_tokens_unprocessed` (no `get_tokens` preprocessing), offsetting
//!   positions by the match start; `using(this)` re-enters the same lexer;
//! - `default(state)`: emits nothing.

use std::collections::BTreeMap;

use ferrolex_regex::Match;

use crate::runtime::RuntimeError;
use crate::token::{Token, TokenType};

/// A compiled action.
#[derive(Debug, Clone, PartialEq)]
pub enum Action {
    /// Emit the match as one token.
    Token(TokenType),
    /// One optional action per group, group 1 first.
    ByGroups(Vec<Option<Action>>),
    /// Delegate the matched text to a lexer.
    Using {
        /// Lexer to run.
        target: UsingTarget,
        /// Initial state stack, if `state=` was given.
        state: Option<Vec<String>>,
        /// Extra options passed to that lexer.
        options: BTreeMap<String, serde_json::Value>,
    },
}

/// Lexer selected by `using(...)`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum UsingTarget {
    /// `using(this)`.
    This,
    /// Another lexer, by fully qualified Pygments class path.
    Class(String),
}

/// Resolves `using(...)` targets. Implemented by the lexer registry; a target
/// that is not native must make the whole outer lexer fall back.
pub trait LexerResolver {
    /// Tokenize `text` with `target`, appending `(offset, token)` pairs to `out`.
    fn tokenize_with(
        &self,
        target: &UsingTarget,
        state: Option<&[String]>,
        text: &str,
        offset: usize,
        out: &mut Vec<(usize, Token)>,
    ) -> Result<(), RuntimeError>;
}

/// Execute `action` for match `m` over `text`, appending tokens to `out`.
// `out` must stay a Vec: the implementation pushes to it. Clippy only objects
// because the body is still `todo!()`; drop this allow in session 5.
#[allow(clippy::ptr_arg)]
pub fn apply(
    action: &Action,
    m: &Match,
    text: &str,
    resolver: &dyn LexerResolver,
    out: &mut Vec<(usize, Token)>,
) -> Result<(), RuntimeError> {
    todo!("session 5")
}

#[cfg(test)]
mod tests {
    use super::*;

    struct NoLexers;

    impl LexerResolver for NoLexers {
        fn tokenize_with(
            &self,
            target: &UsingTarget,
            state: Option<&[String]>,
            text: &str,
            offset: usize,
            out: &mut Vec<(usize, Token)>,
        ) -> Result<(), RuntimeError> {
            Err(RuntimeError::Fallback("no lexers in this test".into()))
        }
    }

    #[test]
    #[ignore = "session 5: lexer runtime implements bygroups"]
    fn bygroups_skips_empty_token_groups() {
        let kw = TokenType::new("Token.Keyword").unwrap();
        let action = Action::ByGroups(vec![Some(Action::Token(kw)), None]);
        let m = Match::from_spans(vec![Some((0, 0)), Some((0, 0)), None]);
        let mut out = Vec::new();
        apply(&action, &m, "", &NoLexers, &mut out).unwrap();
        assert!(out.is_empty());
    }
}
