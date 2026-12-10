//! Token types and tokens.
//!
//! A token type is stored as its dotted path, exactly as Python prints it:
//! `str(pygments.token.Name.Builtin) == "Token.Name.Builtin"`. Equivalence
//! with Pygments is checked on these strings, so they must match byte for byte.
//! (Session 8 may intern them into integer ids for speed; the spelling stays
//! the external contract.)

use std::fmt;

use serde::{Deserialize, Serialize};

/// Well-known token types used by the runtime itself.
pub mod standard {
    /// The root type.
    pub const TOKEN: &str = "Token";
    /// Emitted for a character no rule matches.
    pub const ERROR: &str = "Token.Error";
    /// Emitted for an unmatched `\n` during error recovery
    /// (`Whitespace` in current Pygments; older versions used `Text`).
    pub const WHITESPACE: &str = "Token.Text.Whitespace";
    /// Plain text.
    pub const TEXT: &str = "Token.Text";
}

/// A Pygments token type, e.g. `Token.Literal.String.Doc`.
#[derive(Debug, Clone, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(transparent)]
pub struct TokenType(String);

/// Returned by [`TokenType::new`] for a malformed path.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct InvalidTokenType(pub String);

impl fmt::Display for InvalidTokenType {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "invalid token type path: {:?}", self.0)
    }
}

impl std::error::Error for InvalidTokenType {}

impl TokenType {
    /// Create a token type from a dotted path. The path must be `Token` or start with `Token.`.
    pub fn new(path: impl Into<String>) -> Result<TokenType, InvalidTokenType> {
        let path = path.into();
        let ok = path == standard::TOKEN || path.starts_with("Token.");
        if ok {
            Ok(TokenType(path))
        } else {
            Err(InvalidTokenType(path))
        }
    }

    /// The dotted path.
    pub fn as_str(&self) -> &str {
        &self.0
    }

    /// Parent type (`Token.Name.Builtin` -> `Token.Name`); `None` for `Token`.
    pub fn parent(&self) -> Option<TokenType> {
        todo!("session 5")
    }

    /// Python's `self in other`: true if `self` equals `other` or descends from it.
    pub fn is_subtype_of(&self, other: &TokenType) -> bool {
        todo!("session 5")
    }
}

impl fmt::Display for TokenType {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

/// One `(tokentype, value)` pair, as yielded by `lexer.get_tokens(text)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Token {
    /// Token type.
    pub ttype: TokenType,
    /// Matched text.
    pub value: String,
}

impl Token {
    /// Create a token.
    pub fn new(ttype: TokenType, value: impl Into<String>) -> Token {
        Token {
            ttype,
            value: value.into(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_paths_outside_token_tree() {
        assert!(TokenType::new("Token").is_ok());
        assert!(TokenType::new("Name.Builtin").is_err());
        assert!(TokenType::new("Tokens.X").is_err());
    }

    #[test]
    #[ignore = "session 5: lexer runtime implements token type hierarchy"]
    fn subtype_relation() {
        let builtin = TokenType::new("Token.Name.Builtin").unwrap();
        let name = TokenType::new("Token.Name").unwrap();
        assert!(builtin.is_subtype_of(&name));
        assert!(!name.is_subtype_of(&builtin));
        assert_eq!(builtin.parent(), Some(name));
    }
}
