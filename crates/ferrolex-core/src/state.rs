//! The lexer state stack and state-table resolution.
//!
//! Semantics follow `RegexLexer.get_tokens_unprocessed` exactly:
//!
//! - a tuple of states is applied left to right: `"#pop"` pops only if more
//!   than one state remains, `"#push"` duplicates the top, a name pushes it;
//! - an integer `-n` (`"#pop:n"`) deletes the top `n` states, but if `n` is
//!   greater than or equal to the depth, everything except the bottom state is
//!   removed;
//! - a bare `"#push"` duplicates the top.
//!
//! Pygments already expands `include()` and `inherit` when it processes a
//! lexer's token table, so extracted IR is normally flat. [`resolve_includes`]
//! exists for hand-written IR and to cross-check the extractor.

use std::collections::BTreeMap;

use crate::ir::{IrError, RuleIr};

/// Index of a compiled state.
pub type StateId = usize;

/// One step of a compiled state change.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StateOp {
    /// Push a state.
    Push(StateId),
    /// `#push`: duplicate the current state.
    PushCurrent,
    /// `#pop` inside a tuple: pop if depth > 1.
    Pop,
}

/// A compiled state change.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Transition {
    /// Apply ops in order.
    Ops(Vec<StateOp>),
    /// `#pop:n`, never removing the bottom state.
    PopN(usize),
}

/// The state stack. Never empty.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StateStack {
    stack: Vec<StateId>,
}

impl StateStack {
    /// A stack containing only `root`.
    pub fn new(root: StateId) -> StateStack {
        let stack = vec![root];
        StateStack { stack }
    }

    /// Start from an explicit stack (`get_tokens_unprocessed(text, stack)`), bottom first.
    pub fn from_states(states: Vec<StateId>) -> StateStack {
        todo!("session 5")
    }

    /// The state whose rules are tried next.
    pub fn current(&self) -> StateId {
        *self.stack.last().expect("state stack is never empty")
    }

    /// Number of states on the stack (always at least 1).
    pub fn depth(&self) -> usize {
        self.stack.len()
    }

    /// Apply a rule's transition.
    pub fn apply(&mut self, transition: &Transition) {
        todo!("session 5")
    }

    /// Error recovery on `\n`: reset to just `root`.
    pub fn reset(&mut self, root: StateId) {
        todo!("session 5")
    }
}

/// Expand `include` and `inherit` rules into flat rule lists.
///
/// `parent` supplies the parent lexer's states for `inherit`.
pub fn resolve_includes(
    states: &BTreeMap<String, Vec<RuleIr>>,
    parent: Option<&BTreeMap<String, Vec<RuleIr>>>,
) -> Result<BTreeMap<String, Vec<RuleIr>>, IrError> {
    todo!("session 5")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "session 5: lexer runtime implements the state stack"]
    fn pop_never_empties_the_stack() {
        let mut stack = StateStack::new(0);
        let push_two = Transition::Ops(vec![StateOp::Push(1), StateOp::Push(2)]);
        stack.apply(&push_two);
        assert_eq!(stack.depth(), 3);
        stack.apply(&Transition::PopN(10));
        assert_eq!(stack.depth(), 1);
        stack.apply(&Transition::Ops(vec![StateOp::Pop]));
        assert_eq!(stack.depth(), 1);
        assert_eq!(stack.current(), 0);
    }
}
