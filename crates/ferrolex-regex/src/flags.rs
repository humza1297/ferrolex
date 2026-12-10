//! Regex flags, using the same bit values as Python's `re` module so the IR can
//! carry a lexer's `flags` attribute through unchanged.

use std::ops::{BitOr, BitOrAssign};

/// A set of `re` flags. Bit values are identical to Python's (`re.M == 8`, ...).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Flags(u32);

impl Flags {
    /// `re.IGNORECASE` / `re.I`.
    pub const IGNORECASE: Flags = Flags(2);
    /// `re.LOCALE` / `re.L`. Invalid for `str` patterns; always rejected.
    pub const LOCALE: Flags = Flags(4);
    /// `re.MULTILINE` / `re.M`. Pygments' `RegexLexer` default.
    pub const MULTILINE: Flags = Flags(8);
    /// `re.DOTALL` / `re.S`.
    pub const DOTALL: Flags = Flags(16);
    /// `re.UNICODE` / `re.U`. The default for `str` patterns.
    pub const UNICODE: Flags = Flags(32);
    /// `re.VERBOSE` / `re.X`.
    pub const VERBOSE: Flags = Flags(64);
    /// `re.DEBUG`. Has no effect on matching.
    pub const DEBUG: Flags = Flags(128);
    /// `re.ASCII` / `re.A`.
    pub const ASCII: Flags = Flags(256);

    const KNOWN: u32 = 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256;

    /// No flags (`re.NOFLAG`).
    pub const fn empty() -> Flags {
        Flags(0)
    }

    /// Raw bits, as Python would report them.
    pub const fn bits(self) -> u32 {
        self.0
    }

    /// Convert Python flag bits. Returns `None` for bits Python does not define here.
    pub const fn from_bits(bits: u32) -> Option<Flags> {
        if bits & !Self::KNOWN == 0 {
            Some(Flags(bits))
        } else {
            None
        }
    }

    /// True if every flag in `other` is set in `self`.
    pub const fn contains(self, other: Flags) -> bool {
        self.0 & other.0 == other.0
    }

    /// Flags set in either.
    pub const fn union(self, other: Flags) -> Flags {
        Flags(self.0 | other.0)
    }

    /// Reject combinations Python rejects for `str` patterns
    /// (`LOCALE` at all, `ASCII` together with `UNICODE`).
    pub fn validate_for_str(self) -> Result<(), crate::Error> {
        todo!("session 3")
    }
}

impl BitOr for Flags {
    type Output = Flags;

    fn bitor(self, rhs: Flags) -> Flags {
        self.union(rhs)
    }
}

impl BitOrAssign for Flags {
    fn bitor_assign(&mut self, rhs: Flags) {
        *self = self.union(rhs);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bits_match_python_re() {
        assert_eq!(Flags::IGNORECASE.bits(), 2);
        assert_eq!(Flags::MULTILINE.bits(), 8);
        assert_eq!(Flags::ASCII.bits(), 256);
        let both = Flags::MULTILINE | Flags::DOTALL;
        assert!(both.contains(Flags::DOTALL));
        assert!(!both.contains(Flags::VERBOSE));
        assert_eq!(Flags::from_bits(24), Some(both));
        assert_eq!(Flags::from_bits(1), None);
    }

    #[test]
    #[ignore = "session 3: regex engine I implements flag validation"]
    fn locale_is_rejected_for_str_patterns() {
        assert!(Flags::LOCALE.validate_for_str().is_err());
        let conflicting = Flags::ASCII | Flags::UNICODE;
        assert!(conflicting.validate_for_str().is_err());
    }
}
