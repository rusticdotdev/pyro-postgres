//! `PostgreSQL` result handlers for Python conversion.

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use zero_postgres::ConnContext;
use zero_postgres::handler::{ExtendedHandler, SimpleHandler};
use zero_postgres::protocol::backend::query::{CommandComplete, DataRow, RowDescription};

use crate::error::{Error, PyroResult};
use crate::from_wire_value::{DataFormat, decode_to_python};
use crate::util::PyTupleBuilder;

/// Handler that collects rows as Python tuples.
pub struct TupleHandler<'py> {
    py: Python<'py>,
    rows: Py<PyList>,
    rows_affected: Option<u64>,
}

impl<'py> TupleHandler<'py> {
    pub fn new(py: Python<'py>) -> Self {
        Self {
            py,
            rows: PyList::empty(py).unbind(),
            rows_affected: None,
        }
    }

    pub fn into_rows(self) -> Py<PyList> {
        self.rows
    }

    pub fn rows_affected(&self) -> Option<u64> {
        self.rows_affected
    }
}

impl SimpleHandler for TupleHandler<'_> {
    type Error = Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> PyroResult<()> {
        let fields = cols.fields();
        let tuple = PyTupleBuilder::new(self.py, fields.len());

        for (i, (field, value)) in fields.iter().zip(row.iter()).enumerate() {
            let py_value = match value {
                None => self.py.None().into_bound(self.py),
                Some(bytes) => {
                    decode_to_python(self.py, DataFormat::Text, field.type_oid(), bytes, context)
                        .map_err(Error::from_decode_error)?
                        .into_bound(self.py)
                }
            };
            tuple.set(i, py_value);
        }

        self.rows
            .bind(self.py)
            .append(tuple.build(self.py))
            .map_err(Error::from_decode_error)?;
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for TupleHandler<'_> {
    type Error = Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> PyroResult<()> {
        let fields = cols.fields();
        let tuple = PyTupleBuilder::new(self.py, fields.len());

        for (i, (field, value)) in fields.iter().zip(row.iter()).enumerate() {
            let py_value = match value {
                None => self.py.None().into_bound(self.py),
                Some(bytes) => decode_to_python(
                    self.py,
                    DataFormat::Binary,
                    field.type_oid(),
                    bytes,
                    context,
                )
                .map_err(Error::from_decode_error)?
                .into_bound(self.py),
            };
            tuple.set(i, py_value);
        }

        self.rows
            .bind(self.py)
            .append(tuple.build(self.py))
            .map_err(Error::from_decode_error)?;
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

/// Handler that collects rows as Python dicts.
pub struct DictHandler<'py> {
    py: Python<'py>,
    rows: Py<PyList>,
    rows_affected: Option<u64>,
}

impl<'py> DictHandler<'py> {
    pub fn new(py: Python<'py>) -> Self {
        Self {
            py,
            rows: PyList::empty(py).unbind(),
            rows_affected: None,
        }
    }

    pub fn into_rows(self) -> Py<PyList> {
        self.rows
    }

    pub fn rows_affected(&self) -> Option<u64> {
        self.rows_affected
    }
}

impl SimpleHandler for DictHandler<'_> {
    type Error = Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> PyroResult<()> {
        let dict = PyDict::new(self.py);

        for (field, value) in cols.iter().zip(row.iter()) {
            let py_value = match value {
                None => self.py.None().into_bound(self.py),
                Some(bytes) => {
                    decode_to_python(self.py, DataFormat::Text, field.type_oid(), bytes, context)
                        .map_err(Error::from_decode_error)?
                        .into_bound(self.py)
                }
            };
            dict.set_item(field.name, py_value)
                .map_err(Error::from_decode_error)?;
        }

        self.rows
            .bind(self.py)
            .append(dict)
            .map_err(Error::from_decode_error)?;
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for DictHandler<'_> {
    type Error = Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> PyroResult<()> {
        let dict = PyDict::new(self.py);

        for (field, value) in cols.iter().zip(row.iter()) {
            let py_value = match value {
                None => self.py.None().into_bound(self.py),
                Some(bytes) => decode_to_python(
                    self.py,
                    DataFormat::Binary,
                    field.type_oid(),
                    bytes,
                    context,
                )
                .map_err(Error::from_decode_error)?
                .into_bound(self.py),
            };
            dict.set_item(field.name, py_value)
                .map_err(Error::from_decode_error)?;
        }

        self.rows
            .bind(self.py)
            .append(dict)
            .map_err(Error::from_decode_error)?;
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

/// Handler that discards all results.
#[derive(Default)]
pub struct DropHandler {
    pub rows_affected: Option<u64>,
}

impl SimpleHandler for DropHandler {
    type Error = Error;

    fn row(
        &mut self,
        _cols: RowDescription<'_>,
        _row: DataRow<'_>,
        _context: &ConnContext,
    ) -> PyroResult<()> {
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for DropHandler {
    type Error = Error;

    fn row(
        &mut self,
        _cols: RowDescription<'_>,
        _row: DataRow<'_>,
        _context: &ConnContext,
    ) -> PyroResult<()> {
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> PyroResult<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}
