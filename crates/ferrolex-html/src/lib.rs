//! # ferrolex-html
//!
//! An HTML formatter whose output is byte-identical to
//! `pygments.formatters.HtmlFormatter` for the same tokens and options.
//!
//! Only options that have been proven identical are supported. Any other
//! option, or a value this formatter cannot reproduce, makes
//! [`HtmlFormatter::check_supported`] fail and the caller uses Pygments'
//! formatter instead.
//!
//! Details to reproduce include: HTML escaping (`&`, `<`, `>`, `"`, `'` ->
//! `&#39;`), CSS class names from `STANDARD_TYPES` with `-Suffix` for
//! non-standard subtypes, merging of adjacent tokens with the same class,
//! line splitting for `linenos`/`hl_lines`/`lineanchors`, and the exact
//! wrapper markup (`<div class="highlight"><pre><span></span>...`).
//!
//! **Status: scaffolding.** Signatures only; behaviour is `todo!()`.

#![forbid(unsafe_code)]
// Scaffolding: stub signatures name parameters they do not use yet.
#![allow(unused_variables)]

use std::fmt;

use ferrolex_core::{Token, TokenType};

/// Line-number mode (`linenos` option).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum LineNumbers {
    /// `linenos=False` (default).
    #[default]
    None,
    /// `linenos="table"`.
    Table,
    /// `linenos="inline"`.
    Inline,
}

/// `HtmlFormatter` options. Defaults equal Pygments' defaults.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HtmlOptions {
    /// `nowrap`.
    pub nowrap: bool,
    /// `full`.
    pub full: bool,
    /// `title` (used with `full`).
    pub title: String,
    /// `style` name.
    pub style: String,
    /// `noclasses`: inline styles instead of CSS classes.
    pub noclasses: bool,
    /// `classprefix`.
    pub classprefix: String,
    /// `cssclass`.
    pub cssclass: String,
    /// `cssstyles`.
    pub cssstyles: String,
    /// `prestyles`.
    pub prestyles: String,
    /// `linenos`.
    pub linenos: LineNumbers,
    /// `linenostart`.
    pub linenostart: usize,
    /// `linenostep`.
    pub linenostep: usize,
    /// `linenospecial`.
    pub linenospecial: usize,
    /// `nobackground`.
    pub nobackground: bool,
    /// `lineseparator`.
    pub lineseparator: String,
    /// `lineanchors`.
    pub lineanchors: String,
    /// `linespans`.
    pub linespans: String,
    /// `anchorlinenos`.
    pub anchorlinenos: bool,
    /// `hl_lines` (1-based).
    pub hl_lines: Vec<usize>,
    /// `wrapcode`.
    pub wrapcode: bool,
    /// `filename`.
    pub filename: String,
}

impl Default for HtmlOptions {
    fn default() -> Self {
        HtmlOptions {
            nowrap: false,
            full: false,
            title: String::new(),
            style: "default".to_owned(),
            noclasses: false,
            classprefix: String::new(),
            cssclass: "highlight".to_owned(),
            cssstyles: String::new(),
            prestyles: String::new(),
            linenos: LineNumbers::None,
            linenostart: 1,
            linenostep: 1,
            linenospecial: 0,
            nobackground: false,
            lineseparator: "\n".to_owned(),
            lineanchors: String::new(),
            linespans: String::new(),
            anchorlinenos: false,
            hl_lines: Vec::new(),
            wrapcode: false,
            filename: String::new(),
        }
    }
}

/// An option or value this formatter cannot (yet) reproduce exactly.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Unsupported {
    /// Option name.
    pub option: String,
    /// Why it is unsupported.
    pub reason: String,
}

impl fmt::Display for Unsupported {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "unsupported option {}: {}", self.option, self.reason)
    }
}

impl std::error::Error for Unsupported {}

/// The formatter.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HtmlFormatter {
    options: HtmlOptions,
}

impl HtmlFormatter {
    /// Create a formatter. Call [`HtmlFormatter::check_supported`] before relying on it.
    pub fn new(options: HtmlOptions) -> HtmlFormatter {
        HtmlFormatter { options }
    }

    /// The options in use.
    pub fn options(&self) -> &HtmlOptions {
        &self.options
    }

    /// Fail if any option is outside the proven-identical subset.
    pub fn check_supported(&self) -> Result<(), Unsupported> {
        todo!("session 7")
    }

    /// `highlight(code, lexer, HtmlFormatter(**options))` for already-lexed tokens.
    pub fn format(&self, tokens: &[Token]) -> String {
        todo!("session 7")
    }

    /// `formatter.get_style_defs(arg)`.
    pub fn style_defs(&self, arg: &str) -> String {
        todo!("session 7")
    }
}

/// Pygments' `html.escape`-like table: `&`, `<`, `>`, `"` and `'` (as `&#39;`).
pub fn escape_html(text: &str) -> String {
    todo!("session 7")
}

/// CSS class for a token type, e.g. `Token.Name.Builtin` -> `nb`,
/// `Token.Name.Builtin.Custom` -> `nb-Custom`.
pub fn css_class(ttype: &TokenType) -> String {
    todo!("session 7")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_options_match_pygments() {
        let formatter = HtmlFormatter::new(HtmlOptions::default());
        let options = formatter.options();
        assert_eq!(options.cssclass, "highlight");
        assert_eq!(options.style, "default");
        assert_eq!(options.linenos, LineNumbers::None);
        assert_eq!(options.linenostart, 1);
    }

    #[test]
    #[ignore = "session 7: HTML formatter implements escaping"]
    fn escapes_like_pygments() {
        let escaped = escape_html("<a href='x'>&</a>");
        assert_eq!(escaped, "&lt;a href=&#39;x&#39;&gt;&amp;&lt;/a&gt;");
    }

    #[test]
    #[ignore = "session 7: HTML formatter implements CSS class names"]
    fn css_class_for_nonstandard_subtype() {
        let ttype = TokenType::new("Token.Name.Builtin.Custom").unwrap();
        assert_eq!(css_class(&ttype), "nb-Custom");
    }
}
