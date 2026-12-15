use std::sync::Arc;

use either::Either;
use parking_lot::Mutex;
use pyo3::prelude::*;
use pyo3::pybacked::PyBackedStr;
use pyo3::types::{PyDict, PyTuple};
use tokio::sync::OwnedMutexGuard;
use zero_postgres::handler::ExtendedHandler;
use zero_postgres::state::extended::PreparedStatement as ZeroPreparedStatement;
use zero_postgres::tokio::{Conn, Pipeline};

use crate::r#async::conn::AsyncConn;
use crate::r#async::handler::{DictHandler, DropHandler, TupleHandler};
use crate::error::{Error, PyroResult};
use crate::params::Params;
use crate::statement::PreparedStatement;
use crate::util::{PyroFuture, rust_future_into_py};
use crate::zero_params_adapter::ParamsAdapter;

/// Async pipeline mode for batching multiple queries.
///
/// Created via `conn.pipeline()` and used as an async context manager:
///
/// ```python
/// async with conn.pipeline() as p:
///     p.exec("SELECT $1::int", (1,))
///     p.exec("SELECT $1::int", (2,))
///     await p.sync()
///     result1 = await p.read_first()
///     result2 = await p.read_collect()
/// ```
#[pyclass(module = "pyro_postgres.async_", name = "Pipeline")]
pub struct AsyncPipeline {
    pub(crate) conn: Py<AsyncConn>,
    // We store the guard and pipeline in a mutex so we can access them from async methods
    // Using OwnedMutexGuard which is Send and can be moved across tasks
    pub(crate) state: Arc<Mutex<Option<PipelineState>>>,
    pub(crate) entered: std::sync::atomic::AtomicBool,
}

pub(crate) struct PipelineState {
    #[expect(dead_code)]
    guard: OwnedMutexGuard<Option<Conn>>,
    pipeline: Pipeline<'static, 'static>,
    /// Statements stored here to ensure they outlive the pipeline.
    statements: Vec<Py<PreparedStatement>>,
}

const NOT_ENTERED: Error =
    Error::IncorrectApiUsageError("Pipeline not entered - use 'async with conn.pipeline() as p:'");

async fn read<H: ExtendedHandler<Error = zero_postgres::Error>>(
    shared_state: &Mutex<Option<PipelineState>>,
    handler: &mut H,
) -> PyroResult<()> {
    let mut state = shared_state.lock().take().ok_or(NOT_ENTERED)?;
    let result = state.pipeline.read(handler).await;
    *shared_state.lock() = Some(state);
    Ok(result?)
}

#[pymethods]
impl AsyncPipeline {
    fn __aenter__(slf: Py<Self>, py: Python<'_>) -> PyResult<Py<PyroFuture>> {
        let slf_clone = slf.clone_ref(py);
        let conn = slf.borrow(py).conn.clone_ref(py);
        let state_arc = Arc::clone(&slf.borrow(py).state);

        // Check if already entered
        let already_entered = slf
            .borrow(py)
            .entered
            .swap(true, std::sync::atomic::Ordering::SeqCst);
        if already_entered {
            return Err(Error::IncorrectApiUsageError("Pipeline already entered").into());
        }

        rust_future_into_py(py, async move {
            let conn_ref = Python::attach(|py1| Arc::clone(&conn.bind(py1).borrow().inner));

            // Acquire the owned mutex guard - this can be moved across tasks
            let mut guard = conn_ref.lock_owned().await;

            // Get mutable reference to the connection
            if guard.is_none() {
                return Err(Error::ConnectionClosedError);
            }

            // Create the pipeline
            let conn_mut = guard.as_mut().ok_or(Error::ConnectionClosedError)?;
            let pipeline = Pipeline::new(conn_mut);
            // SAFETY: We transmute the Pipeline lifetime to 'static because:
            // 1. We hold Py<AsyncConn> which keeps AsyncConn alive
            // 2. We hold the OwnedMutexGuard which prevents other access and keeps Conn alive
            // 3. Pipeline is dropped before guard in cleanup
            let pipeline: Pipeline<'static, 'static> = unsafe { std::mem::transmute(pipeline) };

            {
                let mut state_guard = state_arc.lock();
                *state_guard = Some(PipelineState {
                    guard,
                    pipeline,
                    statements: Vec::new(),
                });
            }

            // Return self (the pipeline) for the context manager
            Ok(slf_clone)
        })
    }

    #[pyo3(signature = (_exc_type=None, _exc_val=None, _exc_tb=None))]
    fn __aexit__<'py>(
        &self,
        py: Python<'py>,
        _exc_type: Option<&Bound<'_, PyAny>>,
        _exc_val: Option<&Bound<'_, PyAny>>,
        _exc_tb: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Py<PyroFuture>> {
        let state_arc = Arc::clone(&self.state);
        let entered = &self.entered;
        entered.store(false, std::sync::atomic::Ordering::SeqCst);

        rust_future_into_py::<_, bool>(py, async move {
            // Take ownership of the state so we can call async cleanup
            let mut state_opt = {
                let mut state_guard = state_arc.lock();
                state_guard.take()
            };
            if let Some(ref mut state) = state_opt {
                state.pipeline.cleanup().await;
            }
            // state_opt drops here, releasing the connection guard
            Ok(false) // Don't suppress exceptions
        })
    }

    /// Queue a statement execution.
    ///
    /// Accepts either a SQL query string or a prepared `PreparedStatement`.
    #[pyo3(signature = (query, params=Params::default()))]
    fn exec(
        &self,
        query: Either<PyBackedStr, Py<PreparedStatement>>,
        params: Params,
    ) -> PyResult<()> {
        let mut state_guard = self.state.lock();
        let state = state_guard.as_mut().ok_or(NOT_ENTERED)?;

        let params_adapter = ParamsAdapter::new(&params);
        match query {
            Either::Left(sql) => state
                .pipeline
                .exec(sql.to_string(), params_adapter)
                .map_err(Error::from)?,
            Either::Right(stmt_py) => {
                // Store the statement in the pipeline state to keep it alive
                state.statements.push(stmt_py);

                // Get a reference to the stored statement's inner PreparedStatement
                // GIL: PreparedStatement is frozen, so .get() is safe without the GIL.
                // The Py<PreparedStatement> in state.statements keeps it alive.
                let stmt_ref = &state
                    .statements
                    .last()
                    .ok_or(crate::error::Error::LibraryBug("just pushed"))?
                    .get()
                    .inner;
                // SAFETY: The stmt reference points to a PreparedStatement stored in
                // state.statements, which lives until pipeline cleanup.
                let stmt_ref: &'static ZeroPreparedStatement =
                    unsafe { std::mem::transmute(stmt_ref) };

                state
                    .pipeline
                    .exec(stmt_ref, params_adapter)
                    .map_err(Error::from)?;
            }
        }
        Ok(())
    }

    /// Send SYNC message to establish transaction boundary.
    ///
    /// After calling `sync()`, you must read all queued operations in order.
    fn sync(&self, py: Python<'_>) -> PyResult<Py<PyroFuture>> {
        let state_arc = Arc::clone(&self.state);

        rust_future_into_py::<_, ()>(py, async move {
            let mut state = state_arc.lock().take().ok_or(NOT_ENTERED)?;
            let result = state.pipeline.sync().await;
            *state_arc.lock() = Some(state);
            result?;
            Ok(())
        })
    }

    /// Read and return just the first row (or None).
    ///
    /// Results must be read in the same order they were queued.
    #[pyo3(signature = (*, as_dict=false))]
    fn read_first(&self, py: Python<'_>, as_dict: bool) -> PyResult<Py<PyroFuture>> {
        let state_arc = Arc::clone(&self.state);

        rust_future_into_py::<_, Option<Py<PyAny>>>(py, async move {
            if as_dict {
                let mut handler = DictHandler::new();
                read(&state_arc, &mut handler).await?;
                Python::attach(|py1| {
                    let rows = handler.rows_to_python(py1)?;
                    Ok(rows.into_iter().next().map(pyo3::Py::into_any))
                })
            } else {
                let mut handler = TupleHandler::new();
                read(&state_arc, &mut handler).await?;
                Python::attach(|py2| {
                    let rows = handler.rows_to_python(py2)?;
                    Ok(rows.into_iter().next().map(pyo3::Py::into_any))
                })
            }
        })
    }

    /// Read and collect all rows.
    ///
    /// Results must be read in the same order they were queued.
    #[pyo3(signature = (*, as_dict=false))]
    fn read_collect(&self, py: Python<'_>, as_dict: bool) -> PyResult<Py<PyroFuture>> {
        let state_arc = Arc::clone(&self.state);

        rust_future_into_py::<_, Vec<Py<PyAny>>>(py, async move {
            if as_dict {
                let mut handler = DictHandler::new();
                read(&state_arc, &mut handler).await?;
                Python::attach(|py1| {
                    let rows: Vec<Py<PyDict>> = handler.rows_to_python(py1)?;
                    Ok(rows.into_iter().map(pyo3::Py::into_any).collect())
                })
            } else {
                let mut handler = TupleHandler::new();
                read(&state_arc, &mut handler).await?;
                Python::attach(|py2| {
                    let rows: Vec<Py<PyTuple>> = handler.rows_to_python(py2)?;
                    Ok(rows.into_iter().map(pyo3::Py::into_any).collect())
                })
            }
        })
    }

    /// Read and discard all rows.
    ///
    /// Results must be read in the same order they were queued.
    fn read_drop(&self, py: Python<'_>) -> PyResult<Py<PyroFuture>> {
        let state_arc = Arc::clone(&self.state);

        rust_future_into_py::<_, ()>(py, async move {
            let mut handler = DropHandler::default();
            read(&state_arc, &mut handler).await
        })
    }

    /// Returns the number of operations that have been queued but not yet read.
    fn pending_count(&self) -> PyResult<usize> {
        let state_guard = self.state.lock();
        let state = state_guard.as_ref().ok_or(NOT_ENTERED)?;
        Ok(state.pipeline.pending_count())
    }

    /// Returns true if the pipeline is in aborted state due to an error.
    fn is_aborted(&self) -> PyResult<bool> {
        let state_guard = self.state.lock();
        let state = state_guard.as_ref().ok_or(NOT_ENTERED)?;
        Ok(state.pipeline.is_aborted())
    }
}
