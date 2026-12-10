//! Parser for Python `re` pattern syntax, producing an [`Ast`].
//!
//! The parser mirrors CPython's `Lib/re/_parser.py` for the reference Python
//! version, including its quirks: a `{` that does not start a valid repeat is a
//! literal, `\Z` means end of text only, inline flags such as `(?i)` must appear
//! at the start of the pattern, `(?x)` changes how whitespace and `#` are read,
//! and possessive quantifiers / atomic groups exist (3.11+).
//!
//! Flag-dependent constructs are resolved while parsing, so the AST is
//! self-describing: each node records the case-insensitivity, dot-all,
//! multi-line and ASCII settings that were in effect where it appeared
//! (scoped flags like `(?i:...)` make these vary within one pattern).

use crate::{Error, Flags};

/// Parsed pattern plus metadata Python exposes on compiled patterns.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Parsed {
    /// The pattern tree.
    pub ast: Ast,
    /// Number of capturing groups (`pattern.groups`).
    pub group_count: u32,
    /// Named groups (`pattern.groupindex`), in definition order.
    pub group_names: Vec<(String, u32)>,
    /// Effective global flags after applying leading inline flags.
    pub flags: Flags,
}

/// A node in the pattern tree.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Ast {
    /// Matches the empty string.
    Empty,
    /// A single character.
    Literal {
        /// The character.
        ch: char,
        /// Compare case-insensitively (see [`crate::casefold`]).
        icase: bool,
    },
    /// `.`
    Any {
        /// If false, `.` does not match `\n` (the only line break `.` excludes in `re`).
        dotall: bool,
    },
    /// `[...]`, or a class escape such as `\w` used outside brackets.
    Class {
        /// The set of characters.
        set: ClassSet,
        /// Compare case-insensitively.
        icase: bool,
    },
    /// Zero-width assertion.
    Assert(AssertKind),
    /// `(...)`, `(?P<name>...)`, `(?:...)`, `(?i:...)`.
    Group(Box<Group>),
    /// Sequence.
    Concat(Vec<Ast>),
    /// `a|b|c`. The first alternative that leads to an overall match wins.
    Alternation(Vec<Ast>),
    /// `*`, `+`, `?`, `{m,n}` and their lazy / possessive forms.
    Repeat(Box<Repeat>),
    /// `\1`, `(?P=name)`.
    Backref {
        /// Group number.
        group: u32,
        /// Compare case-insensitively.
        icase: bool,
    },
    /// `(?=...)`, `(?!...)`, `(?<=...)`, `(?<!...)`.
    Look(Box<Look>),
    /// `(?(id/name)yes|no)`.
    Conditional(Box<Conditional>),
    /// `(?>...)` atomic group.
    Atomic(Box<Ast>),
}

/// Zero-width assertions, with multi-line / ASCII settings already resolved.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AssertKind {
    /// `\A`, or `^` without MULTILINE.
    StartText,
    /// `^` with MULTILINE: start of text or after `\n`.
    StartLine,
    /// `\Z`: end of text only.
    EndText,
    /// `$` without MULTILINE: end of text, or before a final `\n`.
    EndTextOrFinalNewline,
    /// `$` with MULTILINE: end of text or before any `\n`.
    EndLine,
    /// `\b`.
    WordBoundary {
        /// Use ASCII word characters instead of Python's Unicode definition.
        ascii: bool,
    },
    /// `\B`.
    NotWordBoundary {
        /// Use ASCII word characters instead of Python's Unicode definition.
        ascii: bool,
    },
}

/// A group.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Group {
    /// Capture index, or `None` for non-capturing groups.
    pub index: Option<u32>,
    /// Name for `(?P<name>...)`.
    pub name: Option<String>,
    /// Group body.
    pub node: Ast,
}

/// A quantified node.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Repeat {
    /// The repeated node.
    pub node: Ast,
    /// Minimum count.
    pub min: u32,
    /// Maximum count; `None` means unbounded (Python's `MAXREPEAT`).
    pub max: Option<u32>,
    /// Greedy, lazy or possessive.
    pub kind: RepeatKind,
}

/// Quantifier flavour.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RepeatKind {
    /// `*`
    Greedy,
    /// `*?`
    Lazy,
    /// `*+` (Python 3.11+)
    Possessive,
}

/// A lookaround assertion.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Look {
    /// Direction and polarity.
    pub kind: LookKind,
    /// Body. Python requires lookbehind bodies to have a fixed width.
    pub node: Ast,
}

/// Lookaround direction and polarity.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LookKind {
    /// `(?=...)`
    Ahead,
    /// `(?!...)`
    NotAhead,
    /// `(?<=...)`
    Behind,
    /// `(?<!...)`
    NotBehind,
}

/// `(?(group)yes|no)`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Conditional {
    /// Group number tested.
    pub group: u32,
    /// Branch taken if the group participated.
    pub yes: Ast,
    /// Branch taken otherwise (`Ast::Empty` if absent).
    pub no: Ast,
}

/// A character class.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ClassSet {
    /// `[^...]`
    pub negated: bool,
    /// Union of items.
    pub items: Vec<ClassItem>,
}

/// One member of a character class.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ClassItem {
    /// A single character.
    Char(char),
    /// An inclusive range `a-z`.
    Range(char, char),
    /// `\d`, `\w`, `\s` or their negations.
    Perl {
        /// Which class.
        kind: PerlClass,
        /// `\D`, `\W`, `\S`.
        negated: bool,
        /// ASCII flag in effect.
        ascii: bool,
    },
}

/// The built-in class escapes, with Python's definitions (see [`crate::unicode`]).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PerlClass {
    /// `\d`
    Digit,
    /// `\w`
    Word,
    /// `\s`
    Space,
}

/// Parse `pattern` as Python's `re.compile(pattern, flags)` would.
///
/// Returns [`crate::ErrorKind::Syntax`] wherever Python raises `re.error`, and
/// [`crate::ErrorKind::Unsupported`] for valid constructs this engine does not
/// (yet) reproduce exactly.
pub fn parse(pattern: &str, flags: Flags) -> Result<Parsed, Error> {
    todo!("session 3")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "session 3: regex engine I implements the parser"]
    fn parses_alternation_and_groups() {
        let parsed = parse("(a)|(?P<x>b)", Flags::empty()).unwrap();
        assert_eq!(parsed.group_count, 2);
        assert_eq!(parsed.group_names, vec![("x".to_owned(), 2)]);
    }

    #[test]
    #[ignore = "session 3: regex engine I implements the parser"]
    fn brace_without_valid_repeat_is_literal() {
        // Python: re.fullmatch("a{,x}", "a{,x}") matches.
        assert!(parse("a{,x}", Flags::empty()).is_ok());
    }
}
