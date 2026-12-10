//! What `RegexLexer` does when no rule in the current state matches at `pos`:
//!
//! - if `text[pos] == "\n"`: reset the state stack to `["root"]`, emit
//!   `(Whitespace, "\n")` and advance one character;
//! - otherwise emit `(Error, text[pos])` (one code point) and advance one character;
//! - at end of text, stop.
//!
//! The newline token type changed between Pygments versions (`Text` before
//! `Whitespace` existed), so the type comes from the reference version
//! recorded in the IR, not from a constant baked in here.

use crate::token::Token;

/// Outcome of one recovery step.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Recovery {
    /// Unmatched `\n`: emit the token, reset the stack to root, advance one byte.
    NewlineReset(Token),
    /// Unmatched character: emit an `Error` token and advance past the character.
    ErrorChar(Token),
    /// `pos` is at the end of text: lexing is finished.
    End,
}

/// Decide what to do when nothing matched at byte offset `pos`.
pub fn recover(text: &str, pos: usize) -> Recovery {
    todo!("session 5")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "session 5: lexer runtime implements error recovery"]
    fn end_of_text_stops() {
        assert_eq!(recover("abc", 3), Recovery::End);
    }

    #[test]
    #[ignore = "session 5: lexer runtime implements error recovery"]
    fn error_token_is_one_code_point() {
        match recover("\u{e9}x", 0) {
            Recovery::ErrorChar(token) => assert_eq!(token.value, "\u{e9}"),
            other => panic!("unexpected {other:?}"),
        }
    }
}
