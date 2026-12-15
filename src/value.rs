use pyo3::types::PyByteArray;
use pyo3::{
    prelude::*,
    pybacked::{PyBackedBytes, PyBackedStr},
    types::{PyBytes, PyTzInfo},
};
use time::{Date, OffsetDateTime, PrimitiveDateTime, Time};
use uuid::Uuid;
use zero_postgres::conversion::Interval;

use crate::py_imports::get_json_module;

/// Python wrapper for JSON data.
/// Use this to explicitly send data as JSON type.
#[pyclass(name = "Json", from_py_object)]
#[derive(Clone)]
pub struct PyJson {
    pub data: String,
}

#[pymethods]
impl PyJson {
    #[new]
    fn new(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        let py = data.py();
        // If it's already a string, use it directly
        if data.is_instance_of::<pyo3::types::PyString>() {
            let s = data.extract::<String>()?;
            Ok(Self { data: s })
        } else {
            // Serialize to JSON
            let json_module = get_json_module(py)?;
            let json_str = json_module.call_method1("dumps", (&data,))?;
            let s = json_str.extract::<String>()?;
            Ok(Self { data: s })
        }
    }

    fn __repr__(&self) -> String {
        format!("Json({})", self.data)
    }
}

/// Python wrapper for JSONB data.
/// Use this to explicitly send data as JSONB type.
#[pyclass(name = "Jsonb", from_py_object)]
#[derive(Clone)]
pub struct PyJsonb {
    pub data: String,
}

#[pymethods]
impl PyJsonb {
    #[new]
    fn new(data: &Bound<'_, PyAny>) -> PyResult<Self> {
        let py = data.py();
        // If it's already a string, use it directly
        if data.is_instance_of::<pyo3::types::PyString>() {
            let s = data.extract::<String>()?;
            Ok(Self { data: s })
        } else {
            // Serialize to JSON
            let json_module = get_json_module(py)?;
            let json_str = json_module.call_method1("dumps", (&data,))?;
            let s = json_str.extract::<String>()?;
            Ok(Self { data: s })
        }
    }

    fn __repr__(&self) -> String {
        format!("Jsonb({})", self.data)
    }
}

/// Zero-copy `PostgreSQL` value type using `PyBackedStr` and `PyBackedBytes`
///
/// This enum is similar to the pyro-mysql Value but uses `PyO3`'s zero-copy types
/// for string and byte data, avoiding unnecessary allocations when converting
/// from Python to Rust.
///
/// Note: This type does not implement Clone because `PyBackedBytes` and `PyBackedStr`
/// are non-cloneable zero-copy views into Python objects.
#[derive(Debug)]
pub enum Value {
    /// NULL value
    NULL,

    /// Boolean value
    Bool(bool),

    /// Byte data (zero-copy from Python bytes/bytearray)
    Bytes(PyBackedBytes),

    /// String data (zero-copy from Python str)
    Str(PyBackedStr),

    /// Signed 64-bit integer
    Int(i64),

    /// Unsigned 64-bit integer
    UInt(u64),

    /// 32-bit floating point
    Float(f32),

    /// 64-bit floating point
    Double(f64),

    /// Date
    Date(Date),

    /// Time
    Time(Time),

    /// Naive datetime
    Timestamp(PrimitiveDateTime),

    /// Timezone-aware datetime, converted to UTC
    TimestampTz(OffsetDateTime),

    /// Interval/Duration
    Interval(Interval),

    /// UUID
    Uuid(Uuid),

    /// JSON data (text format, OID 114)
    Json(String),

    /// JSONB data (binary format with version byte, OID 3802)
    Jsonb(String),

    /// Decimal/Numeric data (stored as string for lossless encoding)
    Decimal(PyBackedStr),

    Range(i64, i64),
}

impl FromPyObject<'_, '_> for Value {
    type Error = PyErr;

    fn extract(obj: Borrowed<PyAny>) -> Result<Self, Self::Error> {
        let py = obj.py();

        // Get the type object and its name
        let type_obj = obj.get_type();
        let type_name = type_obj.name()?;

        // Match on type name
        match type_name.to_str()? {
            "NoneType" => Ok(Value::NULL),

            "bool" => {
                let v = obj.extract::<bool>()?;
                Ok(Value::Bool(v))
            }

            "int" => {
                // Try to fit in i64 first, then u64
                if let Ok(v) = obj.extract::<i64>() {
                    Ok(Value::Int(v))
                } else {
                    Ok(Value::UInt(obj.extract::<u64>()?))
                }
            }

            "float" => {
                let v = obj.extract::<f64>()?;
                Ok(Value::Double(v))
            }

            "str" => {
                // Zero-copy string extraction
                let backed_str = obj.extract::<PyBackedStr>()?;
                Ok(Value::Str(backed_str))
            }

            "bytes" => {
                // Zero-copy bytes extraction
                let backed_bytes = obj.extract::<PyBackedBytes>()?;
                Ok(Value::Bytes(backed_bytes))
            }

            "bytearray" => {
                // Extract from bytearray (requires a copy since PyBackedBytes doesn't support bytearray)
                let v = obj.cast::<PyByteArray>()?;
                // We need to create bytes from bytearray
                let bytes_obj = PyBytes::new(py, &v.to_vec());
                let backed_bytes = bytes_obj.extract::<PyBackedBytes>()?;
                Ok(Value::Bytes(backed_bytes))
            }

            "tuple" | "list" | "set" | "frozenset" | "dict" => {
                // Serialize collections to JSON as zero-copy string
                let json_module = get_json_module(py)?;
                let json_str = json_module
                    .call_method1("dumps", (obj,))?
                    .extract::<PyBackedStr>()?;
                Ok(Value::Str(json_str))
            }

            "datetime" => {
                if obj.call_method0("utcoffset")?.is_none() {
                    return Ok(Value::Timestamp(obj.extract()?));
                }
                let utc = obj.call_method1("astimezone", (PyTzInfo::utc(py)?,))?;
                Ok(Value::TimestampTz(utc.extract()?))
            }

            "date" => Ok(Value::Date(obj.extract()?)),

            "time" => {
                if !obj.getattr("tzinfo")?.is_none() {
                    return Err(PyErr::new::<pyo3::exceptions::PyValueError, _>(
                        "datetime.time with tzinfo cannot be sent to PostgreSQL; remove its tzinfo",
                    ));
                }
                Ok(Value::Time(obj.extract()?))
            }

            "timedelta" => {
                let seconds = obj.getattr("seconds")?.extract::<i64>()?;
                let microseconds = obj.getattr("microseconds")?.extract::<i64>()?;
                Ok(Value::Interval(Interval {
                    months: 0,
                    days: obj.getattr("days")?.extract()?,
                    microseconds: seconds * 1_000_000 + microseconds,
                }))
            }

            "Decimal" => {
                // decimal.Decimal - store as string for lossless encoding
                let decimal_str = obj.str()?.extract::<PyBackedStr>()?;
                Ok(Value::Decimal(decimal_str))
            }

            "UUID" => {
                // uuid.UUID - get the 128-bit integer value
                let int_val = obj.getattr("int")?.extract::<u128>()?;
                Ok(Value::Uuid(Uuid::from_u128(int_val)))
            }

            "range" => {
                let step = obj.getattr("step")?.extract::<i64>()?;
                if step != 1 {
                    return Err(PyErr::new::<pyo3::exceptions::PyValueError, _>(format!(
                        "range with step {step} cannot be encoded as a PostgreSQL range"
                    )));
                }
                let start = obj.getattr("start")?.extract::<i64>()?;
                let stop = obj.getattr("stop")?.extract::<i64>()?;
                Ok(Value::Range(start, stop))
            }

            "Json" => {
                // Our PyJson wrapper type
                let json = obj.extract::<PyJson>()?;
                Ok(Value::Json(json.data))
            }

            "Jsonb" => {
                // Our PyJsonb wrapper type
                let jsonb = obj.extract::<PyJsonb>()?;
                Ok(Value::Jsonb(jsonb.data))
            }

            _ => Err(PyErr::new::<pyo3::exceptions::PyTypeError, _>(format!(
                "Unsupported value type: {:?}",
                type_obj.fully_qualified_name()
            ))),
        }
    }
}

impl Value {
    /// Get a reference to the bytes (if this is a Bytes or Str variant)
    pub fn as_bytes(&self) -> Option<&[u8]> {
        match self {
            Value::Bytes(b) => {
                let bytes_ref: &[u8] = b.as_ref();
                Some(bytes_ref)
            }
            Value::Str(s) => {
                let str_ref: &str = s.as_ref();
                Some(str_ref.as_bytes())
            }
            _ => None,
        }
    }

    /// Get a reference to the string (if this is a Str variant)
    pub fn as_str(&self) -> Option<&str> {
        match self {
            Value::Str(s) => {
                let str_ref: &str = s.as_ref();
                Some(str_ref)
            }
            Value::Bytes(b) => {
                let bytes_ref: &[u8] = b.as_ref();
                std::str::from_utf8(bytes_ref).ok()
            }
            _ => None,
        }
    }

    /// Check if this value is NULL
    pub fn is_null(&self) -> bool {
        matches!(self, Value::NULL)
    }
}
