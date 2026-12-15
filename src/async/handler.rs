//! Async `PostgreSQL` result handlers for Python conversion.
//!
//! These handlers collect row data without holding GIL, then convert to Python
//! objects when needed.

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use zero_postgres::handler::{ExtendedHandler, SimpleHandler};
use zero_postgres::protocol::backend::query::{CommandComplete, DataRow, RowDescription};
use zero_postgres::{ConnContext, Result};

use crate::from_wire_value::{DataFormat, decode_to_python};

/// A single row of raw data
struct RawRow {
    /// (oid, bytes or None for NULL)
    columns: Vec<(u32, Option<Vec<u8>>)>,
    /// Column names
    names: Vec<String>,
}

/// Handler that collects rows as raw data for later Python conversion.
#[derive(Default)]
pub struct TupleHandler {
    rows: Vec<RawRow>,
    rows_affected: Option<u64>,
    format: DataFormat,
    context: ConnContext,
}

impl TupleHandler {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn clear(&mut self) {
        self.rows.clear();
        self.rows_affected = None;
        self.format = DataFormat::Text;
    }

    pub fn rows_affected(&self) -> Option<u64> {
        self.rows_affected
    }

    /// Convert collected rows to Python tuples
    pub fn rows_to_python(&self, py: Python<'_>) -> PyResult<Vec<Py<PyTuple>>> {
        let mut result = Vec::with_capacity(self.rows.len());

        for row in &self.rows {
            let mut tuple_values = Vec::with_capacity(row.columns.len());
            for (oid, data) in &row.columns {
                let py_value = match data {
                    None => py.None(),
                    Some(bytes) => decode_to_python(py, self.format, *oid, bytes, &self.context)?,
                };
                tuple_values.push(py_value);
            }
            let tuple = PyTuple::new(py, tuple_values)?;
            result.push(tuple.unbind());
        }

        Ok(result)
    }
}

impl SimpleHandler for TupleHandler {
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> Result<()> {
        self.format = DataFormat::Text;
        if self.rows.is_empty() {
            self.context = context.clone();
        }
        let fields = cols.fields();
        let mut columns = Vec::with_capacity(fields.len());
        let mut names = Vec::with_capacity(fields.len());

        for (field, value) in fields.iter().zip(row.iter()) {
            names.push(field.name.to_string());
            columns.push((field.type_oid(), value.map(<[u8]>::to_vec)));
        }

        self.rows.push(RawRow { columns, names });
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for TupleHandler {
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> Result<()> {
        self.format = DataFormat::Binary;
        if self.rows.is_empty() {
            self.context = context.clone();
        }
        let fields = cols.fields();
        let mut columns = Vec::with_capacity(fields.len());
        let mut names = Vec::with_capacity(fields.len());

        for (field, value) in fields.iter().zip(row.iter()) {
            names.push(field.name.to_string());
            columns.push((field.type_oid(), value.map(<[u8]>::to_vec)));
        }

        self.rows.push(RawRow { columns, names });
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

/// Handler that collects rows as raw data for later Python dict conversion.
#[derive(Default)]
pub struct DictHandler {
    rows: Vec<RawRow>,
    rows_affected: Option<u64>,
    format: DataFormat,
    context: ConnContext,
}

impl DictHandler {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn clear(&mut self) {
        self.rows.clear();
        self.rows_affected = None;
        self.format = DataFormat::Text;
    }

    pub fn rows_affected(&self) -> Option<u64> {
        self.rows_affected
    }

    /// Convert collected rows to Python dicts
    pub fn rows_to_python(&self, py: Python<'_>) -> PyResult<Vec<Py<PyDict>>> {
        let mut result = Vec::with_capacity(self.rows.len());

        for row in &self.rows {
            let dict = PyDict::new(py);

            for ((oid, data), name) in row.columns.iter().zip(row.names.iter()) {
                let py_value = match data {
                    None => py.None(),
                    Some(bytes) => decode_to_python(py, self.format, *oid, bytes, &self.context)?,
                };
                dict.set_item(name, py_value)?;
            }

            result.push(dict.unbind());
        }

        Ok(result)
    }
}

impl SimpleHandler for DictHandler {
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> Result<()> {
        self.format = DataFormat::Text;
        if self.rows.is_empty() {
            self.context = context.clone();
        }
        let fields = cols.fields();
        let mut columns = Vec::with_capacity(fields.len());
        let mut names = Vec::with_capacity(fields.len());

        for (field, value) in fields.iter().zip(row.iter()) {
            names.push(field.name.to_string());
            columns.push((field.type_oid(), value.map(<[u8]>::to_vec)));
        }

        self.rows.push(RawRow { columns, names });
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for DictHandler {
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        cols: RowDescription<'_>,
        row: DataRow<'_>,
        context: &ConnContext,
    ) -> Result<()> {
        self.format = DataFormat::Binary;
        if self.rows.is_empty() {
            self.context = context.clone();
        }
        let fields = cols.fields();
        let mut columns = Vec::with_capacity(fields.len());
        let mut names = Vec::with_capacity(fields.len());

        for (field, value) in fields.iter().zip(row.iter()) {
            names.push(field.name.to_string());
            columns.push((field.type_oid(), value.map(<[u8]>::to_vec)));
        }

        self.rows.push(RawRow { columns, names });
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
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
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        _cols: RowDescription<'_>,
        _row: DataRow<'_>,
        _context: &ConnContext,
    ) -> Result<()> {
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}

impl ExtendedHandler for DropHandler {
    type Error = zero_postgres::Error;

    fn row(
        &mut self,
        _cols: RowDescription<'_>,
        _row: DataRow<'_>,
        _context: &ConnContext,
    ) -> Result<()> {
        Ok(())
    }

    fn result_end(&mut self, complete: CommandComplete<'_>) -> Result<()> {
        self.rows_affected = complete.rows_affected();
        Ok(())
    }
}
