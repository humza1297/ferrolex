//! Lowers a parsed [`Ast`](crate::syntax::Ast) into a [`Program`] for the
//! backtracking VM.
//!
//! The instruction set below is provisional; session 3 settles it. Whatever it
//! becomes, it must preserve `_sre` semantics exactly: alternation order,
//! greedy/lazy/possessive repeats, Python's rules for resetting captures inside
//! repeated groups, and its handling of repeats whose body can match empty.

use crate::syntax::{AssertKind, ClassSet, LookKind, Parsed};
use crate::Error;

/// Index of an instruction in [`Program::insts`].
pub type InstPtr = usize;

/// One VM instruction.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Inst {
    /// Match one character.
    Char {
        /// The character.
        ch: char,
        /// Compare case-insensitively.
        icase: bool,
    },
    /// Match any character (except `\n` unless `dotall`).
    Any {
        /// DOTALL in effect.
        dotall: bool,
    },
    /// Match a character from `Program::classes[index]`.
    Class {
        /// Index into [`Program::classes`].
        index: usize,
        /// Compare case-insensitively.
        icase: bool,
    },
    /// Zero-width assertion.
    Assert(AssertKind),
    /// Try `first`; on failure backtrack into `second`. Order encodes greediness.
    Split {
        /// Preferred branch.
        first: InstPtr,
        /// Fallback branch.
        second: InstPtr,
    },
    /// Unconditional jump.
    Jump(InstPtr),
    /// Record the current position in capture slot `n` (2 slots per group).
    Save(usize),
    /// Match the text captured by a group.
    Backref {
        /// Group number.
        group: u32,
        /// Compare case-insensitively.
        icase: bool,
    },
    /// Run a lookaround sub-program starting at `body`, then continue at `next`.
    Look {
        /// Direction and polarity.
        kind: LookKind,
        /// First instruction of the body (ends in `SubMatch`).
        body: InstPtr,
        /// Continuation after the assertion.
        next: InstPtr,
    },
    /// Run `body` once without allowing backtracking into it, then continue at `next`.
    Atomic {
        /// First instruction of the body (ends in `SubMatch`).
        body: InstPtr,
        /// Continuation.
        next: InstPtr,
    },
    /// Branch on whether a group participated (`(?(1)yes|no)`).
    GroupExists {
        /// Group number.
        group: u32,
        /// Taken if the group matched.
        yes: InstPtr,
        /// Taken otherwise.
        no: InstPtr,
    },
    /// End of a lookaround or atomic body.
    SubMatch,
    /// Overall success.
    Match,
}

/// A compiled pattern.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Program {
    /// Instructions.
    pub insts: Vec<Inst>,
    /// Character classes referenced by [`Inst::Class`].
    pub classes: Vec<ClassSet>,
    /// Number of capturing groups (excluding group 0).
    pub group_count: usize,
    /// Entry point.
    pub start: InstPtr,
}

/// Compile a parsed pattern.
pub fn compile(parsed: &Parsed) -> Result<Program, Error> {
    todo!("session 3")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::syntax::parse;
    use crate::Flags;

    #[test]
    #[ignore = "session 3: regex engine I implements the compiler"]
    fn compiles_groups() {
        let parsed = parse("(a)(b)?", Flags::empty()).unwrap();
        let program = compile(&parsed).unwrap();
        assert_eq!(program.group_count, 2);
        assert_eq!(program.insts.last(), Some(&Inst::Match));
    }
}
