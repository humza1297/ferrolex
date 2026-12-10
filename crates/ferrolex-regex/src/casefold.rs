//! Case-insensitive matching as `_sre` performs it for `str` patterns.
//!
//! Python's `re.IGNORECASE` is not full Unicode case folding. Two characters
//! match if their simple lowercase mappings are equal, plus a small set of
//! extra equivalences from CPython's `Lib/re/_casefix.py` (for example
//! `'s'`/`'ſ'` (U+017F) and `'k'`/`'K'` (KELVIN SIGN, U+212A)). There are no
//! multi-character expansions: `'ß'` does not match `"ss"`.
//!
//! With the ASCII flag, only ASCII letters are folded.
//!
//! Tables are generated from the reference CPython in session 4.

/// Python's single-character lowercase mapping (`_sre.unicode_tolower`).
pub fn lower(c: char) -> char {
    todo!("session 4")
}

/// Python's single-character uppercase mapping (`_sre.unicode_toupper`).
pub fn upper(c: char) -> char {
    todo!("session 4")
}

/// Extra case equivalents from `_casefix` for `c` (empty for most characters).
pub fn extra_equivalents(c: char) -> &'static [char] {
    todo!("session 4")
}

/// True if `a` and `b` match each other under IGNORECASE.
pub fn eq_ignore_case(a: char, b: char, ascii: bool) -> bool {
    todo!("session 4")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "session 4: regex engine II implements case folding"]
    fn kelvin_and_long_s() {
        assert!(eq_ignore_case('k', '\u{212a}', false));
        assert!(eq_ignore_case('s', '\u{17f}', false));
        assert!(!eq_ignore_case('k', '\u{212a}', true));
    }
}
