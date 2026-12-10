//! # ferrolex-py
//!
//! PyO3 bindings, built by maturin as the extension module `ferrolex._native`.
//! The public Python API lives in `python/ferrolex/__init__.py`; this module
//! only exposes the native pieces it needs.
//!
//! Contract with the Python side: a function here either returns output that
//! is identical to Pygments, or raises. `NotImplementedError` (and, later, a
//! dedicated fallback exception) tells the Python layer to use Pygments.
//!
//! **Status: scaffolding.** Nothing is native yet; every lexer falls back.

// Scaffolding: stub signatures name parameters they do not use yet.
#![allow(unused_variables)]

use ferrolex_core::Token;
use ferrolex_html::{HtmlFormatter, HtmlOptions};
use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

/// Aliases of lexers that run natively. Empty until lexers are proven equivalent.
pub fn native_lexer_names() -> Vec<String> {
    Vec::new()
}

/// Tokenize with a native lexer, like `list(lexer.get_tokens(text))`.
pub fn tokenize_native(lexer: &str, text: &str) -> Result<Vec<Token>, String> {
    todo!("session 7")
}

/// Tokenize with a native lexer and format with default `HtmlFormatter` options.
pub fn highlight_html_native(lexer: &str, text: &str) -> Result<String, String> {
    let formatter = HtmlFormatter::new(HtmlOptions::default());
    let tokens = tokenize_native(lexer, text)?;
    Ok(formatter.format(&tokens))
}

fn not_implemented(what: &str, session: u32) -> PyErr {
    let message = format!("{what} is not implemented yet (session {session})");
    PyNotImplementedError::new_err(message)
}

/// Version of the native extension.
#[pyfunction]
fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

/// Aliases of lexers ferrolex runs natively. Every other lexer falls back to Pygments.
#[pyfunction]
fn native_lexers() -> Vec<String> {
    native_lexer_names()
}

/// Tokenize `text` with a native lexer, returning `[(ttype, value), ...]`.
#[pyfunction]
fn tokenize(lexer: &str, text: &str) -> PyResult<Vec<(String, String)>> {
    Err(not_implemented("tokenize", 7))
}

/// Tokenize and format as HTML with default `HtmlFormatter` options.
#[pyfunction]
fn highlight_html(lexer: &str, text: &str) -> PyResult<String> {
    Err(not_implemented("highlight_html", 7))
}

/// The `ferrolex._native` extension module.
#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(native_lexers, m)?)?;
    m.add_function(wrap_pyfunction!(tokenize, m)?)?;
    m.add_function(wrap_pyfunction!(highlight_html, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_lexer_is_native_yet() {
        assert!(native_lexer_names().is_empty());
    }

    #[test]
    #[ignore = "session 7: bindings run native lexers"]
    fn tokenize_native_returns_tokens() {
        let tokens = tokenize_native("json", "{}\n").unwrap();
        assert!(!tokens.is_empty());
    }
}
