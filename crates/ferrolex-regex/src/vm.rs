//! Backtracking VM that executes a [`Program`] with `_sre` match semantics:
//! leftmost match, first successful alternative wins (not leftmost-longest),
//! Python's capture rules inside repeats, and Python's empty-match handling.
//!
//! Python has no step limit, so a catastrophic pattern can run for a very long
//! time. This VM has a step budget instead; exceeding it is reported as
//! [`ExecError::BudgetExceeded`] and the caller hands that input to Pygments.
//! The output is then still correct, only slower.

use std::fmt;

use crate::compile::Program;
use crate::Match;

/// How the match is anchored.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Anchor {
    /// `pattern.match(text, pos)`: must start at `pos`.
    Start,
    /// `pattern.search(text, pos)`: may start anywhere at or after `pos`.
    Unanchored,
    /// `pattern.fullmatch(text, pos)`: must start at `pos` and end at the end of text.
    Full,
}

/// Execution failure (not the same as "no match").
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ExecError {
    /// The step budget ran out before a result was known.
    BudgetExceeded {
        /// Steps executed.
        steps: u64,
    },
}

impl fmt::Display for ExecError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ExecError::BudgetExceeded { steps } => {
                write!(f, "regex step budget exceeded after {steps} steps")
            }
        }
    }
}

impl std::error::Error for ExecError {}

/// Resource limits for one execution.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Limits {
    /// Maximum VM steps before giving up with [`ExecError::BudgetExceeded`].
    pub max_steps: u64,
}

impl Default for Limits {
    fn default() -> Self {
        Limits {
            max_steps: 10_000_000,
        }
    }
}

/// Run `program` on `haystack` starting at byte offset `pos` with default limits.
pub fn exec(
    program: &Program,
    haystack: &str,
    pos: usize,
    anchor: Anchor,
) -> Result<Option<Match>, ExecError> {
    exec_with_limits(program, haystack, pos, anchor, Limits::default())
}

/// Run `program` with explicit limits.
pub fn exec_with_limits(
    program: &Program,
    haystack: &str,
    pos: usize,
    anchor: Anchor,
    limits: Limits,
) -> Result<Option<Match>, ExecError> {
    todo!("session 3")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Flags, Regex};

    #[test]
    fn default_budget_is_nonzero() {
        assert!(Limits::default().max_steps > 0);
    }

    #[test]
    #[ignore = "session 3: regex engine I implements the VM"]
    fn first_alternative_wins() {
        // Python: re.match("a|ab", "ab").group() == "a"
        let re = Regex::new("a|ab", Flags::empty()).unwrap();
        let m = re.match_at("ab", 0).unwrap().unwrap();
        assert_eq!(m.span(), (0, 1));
    }

    #[test]
    #[ignore = "session 4: regex engine II implements lookbehind"]
    fn lookbehind_sees_text_before_pos() {
        // Python: re.compile("(?<=a)b").match("ab", 1) matches.
        let re = Regex::new("(?<=a)b", Flags::empty()).unwrap();
        assert!(re.match_at("ab", 1).unwrap().is_some());
    }
}
