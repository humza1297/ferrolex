//! # ferrolex-regex
//!
//! A regular expression engine that reproduces the semantics of CPython's `re`
//! module (the `_sre` engine) for `str` patterns, so that Pygments' lexer
//! regexes match exactly the same text, at exactly the same positions, with
//! exactly the same group spans as they do under Python.
//!
//! **Status: scaffolding.** Types and signatures are in place; the parser,
//! compiler and VM bodies are `todo!()`.
//!
//! Pipeline: pattern text -> [`syntax::parse`] -> [`syntax::Ast`] ->
//! [`compile::compile`] -> [`compile::Program`] -> [`vm::exec`].
//!
//! Positions: Python indexes `str` by code point. This crate works on `&str`
//! and reports byte offsets that always fall on `char` boundaries; callers
//! convert at the boundary if they need Python indices.
//!
//! Anything this engine cannot reproduce exactly must be rejected with
//! [`ErrorKind::Unsupported`] so the lexer that uses it falls back to Pygments.

#![forbid(unsafe_code)]
// Scaffolding: stub signatures name parameters they do not use yet.
#![allow(unused_variables)]

pub mod casefold;
pub mod compile;
pub mod flags;
pub mod syntax;
pub mod unicode;
pub mod vm;

use std::fmt;

pub use flags::Flags;

/// Error produced while parsing or compiling a pattern.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error {
    /// What went wrong.
    pub kind: ErrorKind,
    /// Byte offset into the pattern, when known (mirrors `re.error.pos`).
    pub offset: Option<usize>,
    /// Human-readable message; for `Syntax` errors it should match Python's.
    pub message: String,
}

/// Classification of pattern errors.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ErrorKind {
    /// The pattern is invalid in Python too (`re.error`).
    Syntax,
    /// The pattern is valid Python, but this engine cannot prove it matches
    /// identically. The owning lexer must be marked fallback.
    Unsupported,
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self.offset {
            Some(offset) => write!(f, "{} at position {}", self.message, offset),
            None => write!(f, "{}", self.message),
        }
    }
}

impl std::error::Error for Error {}

/// A compiled regular expression.
#[derive(Debug, Clone)]
pub struct Regex {
    pattern: String,
    flags: Flags,
    program: compile::Program,
}

impl Regex {
    /// Compile `pattern` with `flags`, like `re.compile(pattern, flags)`.
    pub fn new(pattern: &str, flags: Flags) -> Result<Regex, Error> {
        let parsed = syntax::parse(pattern, flags)?;
        let program = compile::compile(&parsed)?;
        Ok(Regex {
            pattern: pattern.to_owned(),
            flags: parsed.flags,
            program,
        })
    }

    /// The source pattern.
    pub fn as_str(&self) -> &str {
        &self.pattern
    }

    /// Effective flags, including global inline flags such as `(?i)`.
    pub fn flags(&self) -> Flags {
        self.flags
    }

    /// Number of capturing groups (`pattern.groups` in Python).
    pub fn group_count(&self) -> usize {
        self.program.group_count
    }

    /// Python `pattern.match(text, pos)`: the match must start at `pos`.
    ///
    /// As in Python, `^` and `\A` still refer to the real start of `haystack`,
    /// and lookbehind may inspect text before `pos`. Pygments relies on this.
    pub fn match_at(&self, haystack: &str, pos: usize) -> Result<Option<Match>, vm::ExecError> {
        vm::exec(&self.program, haystack, pos, vm::Anchor::Start)
    }

    /// Python `pattern.search(text, pos)`: leftmost match starting at or after `pos`.
    pub fn search_at(&self, haystack: &str, pos: usize) -> Result<Option<Match>, vm::ExecError> {
        vm::exec(&self.program, haystack, pos, vm::Anchor::Unanchored)
    }
}

/// A successful match. All spans are byte offsets into the haystack.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Match {
    /// Index 0 is the whole match; index `i` is group `i` (`None` if it did not participate).
    spans: Vec<Option<(usize, usize)>>,
}

impl Match {
    /// Build a match from group spans. `spans[0]` must be `Some`.
    pub fn from_spans(spans: Vec<Option<(usize, usize)>>) -> Match {
        assert!(
            matches!(spans.first(), Some(Some(_))),
            "group 0 must always participate in a match"
        );
        Match { spans }
    }

    /// Start of the whole match (`m.start()`).
    pub fn start(&self) -> usize {
        self.span().0
    }

    /// End of the whole match (`m.end()`).
    pub fn end(&self) -> usize {
        self.span().1
    }

    /// Span of the whole match (`m.span()`).
    pub fn span(&self) -> (usize, usize) {
        self.spans[0].expect("group 0 always participates")
    }

    /// Span of group `index`, or `None` if it did not participate or does not exist.
    pub fn group(&self, index: usize) -> Option<(usize, usize)> {
        self.spans.get(index).copied().flatten()
    }

    /// Number of capturing groups, excluding group 0.
    pub fn group_count(&self) -> usize {
        self.spans.len() - 1
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn match_reports_spans() {
        let m = Match::from_spans(vec![Some((2, 5)), None, Some((3, 4))]);
        assert_eq!(m.span(), (2, 5));
        assert_eq!(m.group(1), None);
        assert_eq!(m.group(2), Some((3, 4)));
        assert_eq!(m.group(9), None);
        assert_eq!(m.group_count(), 2);
    }

    #[test]
    #[ignore = "session 3: regex engine I implements parse/compile/exec"]
    fn literal_match_at_position() {
        let re = Regex::new("abc", Flags::empty()).unwrap();
        let m = re.match_at("xabc", 1).unwrap().unwrap();
        assert_eq!(m.span(), (1, 4));
    }

    #[test]
    #[ignore = "session 3: regex engine I implements parse/compile/exec"]
    fn caret_does_not_match_at_nonzero_pos_without_multiline() {
        // Python: re.compile("^a").match("ba", 1) is None.
        let re = Regex::new("^a", Flags::empty()).unwrap();
        assert_eq!(re.match_at("ba", 1).unwrap(), None);
    }
}
