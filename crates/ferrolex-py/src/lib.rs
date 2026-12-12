//! # ferrolex-py
//!
//! Bindings for the extension module `ferrolex._native`, built by maturin.
//! The public Python API lives in `python/ferrolex/__init__.py`; this crate
//! only exposes the native pieces it needs.
//!
//! The crate has two layers:
//!
//! - plain Rust functions (this file), tested by `cargo test` without Python;
//! - the PyO3 module ([`python`], only with the `python` feature), a thin
//!   wrapper that converts types and errors.
//!
//! Contract with the Python side: a function here either returns output that
//! is identical to Pygments, or raises. `NotImplementedError` (and, later, a
//! dedicated fallback exception) tells the Python layer to use Pygments.
//!
//! **Status: scaffolding.** Nothing is native yet; every lexer falls back.

// Scaffolding: stub signatures name parameters they do not use yet.
#![allow(unused_variables)]

#[cfg(feature = "python")]
pub mod python;

use ferrolex_core::Token;
use ferrolex_html::{HtmlFormatter, HtmlOptions};

/// Aliases of lexers that run natively. Empty until lexers are proven equivalent.
pub fn native_lexer_names() -> Vec<String> {
    Vec::new()
}

/// Tokenize with a native lexer, like `list(lexer.get_tokens(text))`.
pub fn tokenize_native(lexer: &str, text: &str) -> Result<Vec<Token>, String> {
    todo!("sprint 17")
}

/// Tokenize with a native lexer and format with default `HtmlFormatter` options.
pub fn highlight_html_native(lexer: &str, text: &str) -> Result<String, String> {
    let formatter = HtmlFormatter::new(HtmlOptions::default());
    let tokens = tokenize_native(lexer, text)?;
    Ok(formatter.format(&tokens))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_lexer_is_native_yet() {
        assert!(native_lexer_names().is_empty());
    }

    #[test]
    #[ignore = "sprint 17: bindings run native lexers"]
    fn tokenize_native_returns_tokens() {
        let tokens = tokenize_native("json", "{}\n").unwrap();
        assert!(!tokens.is_empty());
    }
}
