//! Python's definitions of `\w`, `\d` and `\s` for `str` patterns.
//!
//! These follow CPython's `_sre` (`SRE_UNI_IS_*`), which is built on
//! `str.isalnum()`, `str.isdecimal()` and `Py_UNICODE_ISSPACE`. They are NOT
//! the Unicode `\p{...}` properties other engines use, and they differ from
//! Rust's `char::is_alphanumeric` / `char::is_whitespace`.
//!
//! The tables must be generated from the Unicode database of the reference
//! CPython (`unicodedata.unidata_version`), not from Rust's own tables.
//! Session 4 adds the generator and the tables.

/// Unicode version the generated tables correspond to. `None` until generated.
pub const UNIDATA_VERSION: Option<&str> = None;

/// `\w` without ASCII: `c.isalnum() or c == '_'` in Python.
pub fn is_word(c: char) -> bool {
    todo!("session 4")
}

/// `\d` without ASCII: `c.isdecimal()` (general category `Nd`).
pub fn is_digit(c: char) -> bool {
    todo!("session 4")
}

/// `\s` without ASCII: `Py_UNICODE_ISSPACE` (includes `\x1c`-`\x1f`).
pub fn is_space(c: char) -> bool {
    todo!("session 4")
}

/// `\w` with ASCII: `[a-zA-Z0-9_]`.
pub fn is_ascii_word(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

/// `\d` with ASCII: `[0-9]`.
pub fn is_ascii_digit(c: char) -> bool {
    c.is_ascii_digit()
}

/// `\s` with ASCII: `[ \t\n\r\f\v]`.
///
/// Note: Rust's `char::is_ascii_whitespace` excludes `\v` (U+000B); Python includes it.
pub fn is_ascii_space(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c')
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ascii_space_includes_vertical_tab() {
        assert!(is_ascii_space('\x0b'));
        assert!(!'\x0b'.is_ascii_whitespace());
        assert!(!is_ascii_space('\u{a0}'));
    }

    #[test]
    #[ignore = "session 4: regex engine II adds Python Unicode tables"]
    fn python_unicode_classes() {
        // Python: "²".isdecimal() is False, "٠".isdecimal() is True.
        assert!(!is_digit('\u{b2}'));
        assert!(is_digit('\u{660}'));
        // Python: "\x1c".isspace() is True.
        assert!(is_space('\x1c'));
        assert!(is_word('_'));
    }
}
