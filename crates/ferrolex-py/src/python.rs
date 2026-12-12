//! The PyO3 module `ferrolex._native`. Compiled only with the `python` feature.
//!
//! Keep this layer thin: convert arguments, call the plain Rust functions in
//! the crate root, convert results and errors.

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

fn not_implemented(what: &str, sprint: u32) -> PyErr {
    let message = format!("{what} is not implemented yet (sprint {sprint})");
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
    crate::native_lexer_names()
}

/// Tokenize `text` with a native lexer, returning `[(ttype, value), ...]`.
#[pyfunction]
fn tokenize(lexer: &str, text: &str) -> PyResult<Vec<(String, String)>> {
    Err(not_implemented("tokenize", 16))
}

/// Tokenize and format as HTML with default `HtmlFormatter` options.
#[pyfunction]
fn highlight_html(lexer: &str, text: &str) -> PyResult<String> {
    Err(not_implemented("highlight_html", 16))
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
