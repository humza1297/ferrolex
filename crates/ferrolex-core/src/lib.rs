//! # ferrolex-core
//!
//! The lexer side of ferrolex:
//!
//! - [`ir`]: the JSON intermediate form produced by `tools/extract_lexers.py`
//!   from Pygments' processed rule tables.
//! - [`token`]: token types, spelled exactly as Pygments spells them.
//! - [`state`]: the state stack (`#push`, `#pop`, `#pop:n`, tuples of states)
//!   and include/inherit resolution.
//! - [`actions`]: what a matching rule emits (`token`, `bygroups`, `using`, `default`).
//! - [`runtime`]: compiles IR into a [`CompiledLexer`] and runs it, reproducing
//!   `RegexLexer.get_tokens_unprocessed` and `Lexer.get_tokens`.
//! - [`error_recovery`]: what `RegexLexer` does when no rule matches.
//!
//! **Status: scaffolding.** Types and signatures are in place; behaviour is `todo!()`.

#![forbid(unsafe_code)]
// Scaffolding: stub signatures name parameters and fields they do not use yet.
// Remove these allows as the runtime is implemented (sprints 9-10).
#![allow(unused_variables, dead_code)]

pub mod actions;
pub mod error_recovery;
pub mod ir;
pub mod runtime;
pub mod state;
pub mod token;

pub use ir::LexerIr;
pub use runtime::{CompiledLexer, LexerOptions};
pub use token::{Token, TokenType};

#[cfg(test)]
mod tests {
    use super::*;
    use crate::state::StateStack;

    #[test]
    fn construct_basic_types() {
        let ttype = TokenType::new("Token.Keyword").unwrap();
        let token = Token::new(ttype, "def");
        assert_eq!(token.ttype.as_str(), "Token.Keyword");
        assert_eq!(token.value, "def");

        let stack = StateStack::new(0);
        assert_eq!(stack.depth(), 1);
        assert_eq!(stack.current(), 0);

        assert!(LexerOptions::default().ensurenl);
    }
}
