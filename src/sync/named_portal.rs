//! Python wrapper for sync `NamedPortal`.

use pyo3::prelude::*;
use pyo3::types::PyList;
use zero_postgres::Statement;
use zero_postgres::handler::ExtendedHandler;
use zero_postgres::state::extended::{BindStateMachine, ExecutePortalStateMachine};
use zero_postgres::sync::Conn;

use crate::error::{Error, PyroResult};
use crate::sync::conn::SyncConn;
use crate::sync::handler::{DictHandler, TupleHandler};
use crate::zero_params_adapter::ParamsAdapter;

pub(crate) fn bind_portal(
    conn: &mut Conn,
    name: &str,
    query: &str,
    params: &ParamsAdapter<'_>,
) -> PyroResult<()> {
    let (buffer_set, context) = conn.buffer_set_and_context();
    let mut state_machine = BindStateMachine::bind(
        buffer_set,
        name,
        Statement::Sql(query.into()),
        params,
        context,
    )?;
    conn.drive(&mut state_machine)?;
    Ok(())
}

fn execute_portal<H: ExtendedHandler<Error = Error>>(
    conn: &mut Conn,
    name: &str,
    max_rows: u32,
    handler: &mut H,
) -> PyroResult<bool> {
    let (buffer_set, _context) = conn.buffer_set_and_context();
    let mut state_machine = ExecutePortalStateMachine::new(handler, buffer_set, name, max_rows)?;
    conn.drive(&mut state_machine)?;
    match state_machine.take_handler_error() {
        Some(error) => Err(error),
        None => Ok(state_machine.has_more()),
    }
}

/// Python wrapper for a named portal.
///
/// Named portals allow interleaving multiple row streams. Unlike unnamed portals
/// (used in `exec_iter`), named portals can be executed multiple times and can
/// coexist with other portals.
///
/// Created by `Conn.exec_portal()`. Use `execute_collect()` to fetch rows,
/// `is_complete()` to check if all rows have been fetched, and `close()` to
/// clean up the portal.
#[pyclass(module = "pyro_postgres.sync", name = "NamedPortal")]
pub struct SyncNamedPortal {
    /// The portal name on the server
    pub(crate) name: String,
    /// Whether all rows have been fetched
    pub(crate) complete: bool,
    /// Reference to the connection
    pub(crate) conn: Py<SyncConn>,
}

#[pymethods]
impl SyncNamedPortal {
    /// Execute the portal and collect up to `max_rows` rows.
    ///
    /// Returns a list of tuples (or dicts if `as_dict=True`).
    /// Use `max_rows=0` to fetch all remaining rows at once.
    ///
    /// After this call, check `is_complete()` to see if more rows are available.
    #[pyo3(signature = (max_rows, *, as_dict=false))]
    fn exec_collect(
        &mut self,
        py: Python<'_>,
        max_rows: u32,
        as_dict: bool,
    ) -> PyroResult<Py<PyList>> {
        let conn = self.conn.bind(py).borrow();
        let mut guard = conn.inner.lock();
        let inner = guard
            .as_mut()
            .ok_or(crate::error::Error::ConnectionClosedError)?;

        if as_dict {
            let mut handler = DictHandler::new(py);
            let has_more = execute_portal(inner, &self.name, max_rows, &mut handler)?;
            self.complete = !has_more;
            Ok(handler.into_rows())
        } else {
            let mut handler = TupleHandler::new(py);
            let has_more = execute_portal(inner, &self.name, max_rows, &mut handler)?;
            self.complete = !has_more;
            Ok(handler.into_rows())
        }
    }

    /// Check if all rows have been fetched from this portal.
    ///
    /// Returns True if the last `exec_collect()` call fetched all remaining rows.
    fn is_complete(&self) -> bool {
        self.complete
    }

    /// Close the portal, releasing server resources.
    ///
    /// After closing, the portal cannot be used for further fetching.
    /// It's good practice to close portals when done, though they will
    /// also be closed when the transaction ends.
    fn close(&mut self, py: Python<'_>) -> PyroResult<()> {
        let conn = self.conn.bind(py).borrow();
        let mut guard = conn.inner.lock();
        let inner = guard
            .as_mut()
            .ok_or(crate::error::Error::ConnectionClosedError)?;

        inner.lowlevel_close_portal(&self.name)?;
        Ok(())
    }
}
