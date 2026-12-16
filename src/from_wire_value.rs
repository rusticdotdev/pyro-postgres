//! Convert `PostgreSQL` wire format values to Python objects.

use core::net::IpAddr;
use core::ops::Bound;

use pyo3::IntoPyObjectExt;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList, PyRange};
use time::{Date, Duration, OffsetDateTime, PrimitiveDateTime, Time};
use uuid::Uuid;
use zero_postgres::conversion::{FromWireValue, Interval, PgArray, PgRange, numeric_to_string};
use zero_postgres::protocol::types::{Oid, oid};
use zero_postgres::{ConnContext, ValueDecodeError};

use crate::bitstring::BitString;
use crate::py_imports::{
    get_decimal_class, get_ipv4_interface_class, get_ipv4_network_class, get_ipv6_interface_class,
    get_ipv6_network_class,
};

/// Format of a `PostgreSQL` value on the wire.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum DataFormat {
    #[default]
    Text,
    Binary,
}

/// Decode a `PostgreSQL` value to a Python object.
pub fn decode_to_python(
    py: Python<'_>,
    format: DataFormat,
    type_oid: Oid,
    bytes: &[u8],
    context: &ConnContext,
) -> PyResult<Py<PyAny>> {
    match type_oid {
        oid::BOOL => decode::<bool>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::INT2 => decode::<i16>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::INT4 => decode::<i32>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::INT8 => decode::<i64>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::OID | oid::XID | oid::CID => {
            decode::<u32>(format, type_oid, bytes, context)?.into_py_any(py)
        }
        oid::REGPROC
        | oid::REGPROCEDURE
        | oid::REGOPER
        | oid::REGOPERATOR
        | oid::REGCLASS
        | oid::REGTYPE
        | oid::REGROLE
        | oid::REGNAMESPACE
        | oid::REGCONFIG
        | oid::REGDICTIONARY
        | oid::REGCOLLATION
        | oid::REGDATABASE => match format {
            DataFormat::Text => decode::<&str>(format, type_oid, bytes, context)?.into_py_any(py),
            DataFormat::Binary => decode::<u32>(format, type_oid, bytes, context)?.into_py_any(py),
        },
        oid::PG_LSN => match format {
            DataFormat::Text => decode::<&str>(format, type_oid, bytes, context)?.into_py_any(py),
            DataFormat::Binary => decode::<u64>(format, type_oid, bytes, context)?.into_py_any(py),
        },
        oid::OID8 | oid::XID8 => decode::<u64>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::FLOAT4 => {
            shortest_f64(decode::<f32>(format, type_oid, bytes, context)?)?.into_py_any(py)
        }
        oid::FLOAT8 => decode::<f64>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::NUMERIC => numeric_to_python(py, format, type_oid, bytes, context),
        oid::TEXT
        | oid::VARCHAR
        | oid::BPCHAR
        | oid::NAME
        | oid::JSON
        | oid::JSONB
        | oid::JSONPATH
        | oid::XML => decode::<&str>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::CHAR => decode::<&str>(format, oid::TEXT, bytes, context)?.into_py_any(py),
        oid::BYTEA => bytea_to_python(py, format, type_oid, bytes, context),
        oid::BIT | oid::VARBIT => {
            BitString::from(decode::<(Vec<u8>, u32)>(format, type_oid, bytes, context)?)
                .into_py_any(py)
        }
        oid::UUID => decode::<Uuid>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::DATE => decode::<Date>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::TIME => decode::<Time>(format, type_oid, bytes, context)?.into_py_any(py),
        oid::TIMESTAMP => {
            decode::<PrimitiveDateTime>(format, type_oid, bytes, context)?.into_py_any(py)
        }
        oid::TIMESTAMPTZ => {
            decode::<OffsetDateTime>(format, type_oid, bytes, context)?.into_py_any(py)
        }
        oid::INTERVAL => interval_to_python(py, format, type_oid, bytes, context),
        oid::INT4RANGE | oid::INT8RANGE => {
            range_to_python(py, decode(format, type_oid, bytes, context)?)
        }
        oid::INET => inet_to_python(py, decode(format, type_oid, bytes, context)?),
        oid::CIDR => cidr_to_python(py, decode(format, type_oid, bytes, context)?),
        oid::MACADDR => mac_address_to_string(decode::<[u8; 6]>(format, type_oid, bytes, context)?)
            .into_py_any(py),
        oid::MACADDR8 => {
            mac_address_to_string(decode::<[u8; 8]>(format, type_oid, bytes, context)?)
                .into_py_any(py)
        }
        oid::VOID => {
            decode::<()>(format, type_oid, bytes, context)?;
            Ok(py.None())
        }
        oid::BOOL_ARRAY
        | oid::BYTEA_ARRAY
        | oid::CHAR_ARRAY
        | oid::NAME_ARRAY
        | oid::INT8_ARRAY
        | oid::INT2_ARRAY
        | oid::INT4_ARRAY
        | oid::TEXT_ARRAY
        | oid::JSON_ARRAY
        | oid::XML_ARRAY
        | oid::CIDR_ARRAY
        | oid::FLOAT4_ARRAY
        | oid::FLOAT8_ARRAY
        | oid::MACADDR8_ARRAY
        | oid::MONEY_ARRAY
        | oid::MACADDR_ARRAY
        | oid::INET_ARRAY
        | oid::BPCHAR_ARRAY
        | oid::VARCHAR_ARRAY
        | oid::DATE_ARRAY
        | oid::TIME_ARRAY
        | oid::TIMESTAMP_ARRAY
        | oid::TIMESTAMPTZ_ARRAY
        | oid::INTERVAL_ARRAY
        | oid::BIT_ARRAY
        | oid::VARBIT_ARRAY
        | oid::NUMERIC_ARRAY
        | oid::UUID_ARRAY
        | oid::JSONB_ARRAY
        | oid::INT4RANGE_ARRAY
        | oid::TSRANGE_ARRAY
        | oid::TSTZRANGE_ARRAY
        | oid::DATERANGE_ARRAY
        | oid::INT8RANGE_ARRAY
        | oid::JSONPATH_ARRAY => array_to_python(
            py,
            format,
            decode(format, type_oid, bytes, context)?,
            context,
        ),
        oid::TIMETZ => Err(value_error(
            "timetz cannot be converted to datetime.time; cast it to text in the query",
        )),
        _ => match format {
            DataFormat::Text => decode::<&str>(format, type_oid, bytes, context)?.into_py_any(py),
            DataFormat::Binary => Ok(PyBytes::new(py, bytes).into_any().unbind()),
        },
    }
}

fn decode<'a, T: FromWireValue<'a>>(
    format: DataFormat,
    type_oid: Oid,
    bytes: &'a [u8],
    context: &ConnContext,
) -> PyResult<T> {
    match format {
        DataFormat::Text => T::from_text(type_oid, bytes, context),
        DataFormat::Binary => T::from_binary(type_oid, bytes, context),
    }
    .map_err(value_error)
}

fn value_error(error: impl core::fmt::Display) -> PyErr {
    pyo3::exceptions::PyValueError::new_err(error.to_string())
}

fn shortest_f64(value: f32) -> PyResult<f64> {
    ryu::Buffer::new()
        .format(value)
        .parse()
        .map_err(value_error)
}

fn numeric_to_python(
    py: Python<'_>,
    format: DataFormat,
    type_oid: Oid,
    bytes: &[u8],
    context: &ConnContext,
) -> PyResult<Py<PyAny>> {
    let text = match format {
        DataFormat::Text => decode::<String>(format, type_oid, bytes, context)?,
        DataFormat::Binary => numeric_to_string(bytes).map_err(value_error)?,
    };
    Ok(get_decimal_class(py)?.call1((text,))?.unbind())
}

fn bytea_to_python(
    py: Python<'_>,
    format: DataFormat,
    type_oid: Oid,
    bytes: &[u8],
    context: &ConnContext,
) -> PyResult<Py<PyAny>> {
    let python_bytes = match format {
        DataFormat::Text => PyBytes::new(py, &decode::<Vec<u8>>(format, type_oid, bytes, context)?),
        DataFormat::Binary => PyBytes::new(py, decode(format, type_oid, bytes, context)?),
    };
    Ok(python_bytes.into_any().unbind())
}

fn interval_to_python(
    py: Python<'_>,
    format: DataFormat,
    type_oid: Oid,
    bytes: &[u8],
    context: &ConnContext,
) -> PyResult<Py<PyAny>> {
    if format == DataFormat::Text {
        return Err(value_error(
            "interval cannot be read with query methods; use exec, exec_first or exec_iter instead",
        ));
    }
    let interval: Interval = decode(format, type_oid, bytes, context)?;
    if interval.months != 0 {
        return Err(value_error(format!(
            "interval with {} months cannot be converted to datetime.timedelta; cast it to text in the query",
            interval.months
        )));
    }
    let duration =
        Duration::days(interval.days.into()) + Duration::microseconds(interval.microseconds);
    duration.into_py_any(py)
}

fn range_to_python(py: Python<'_>, range: PgRange<i64>) -> PyResult<Py<PyAny>> {
    let overflow = || pyo3::exceptions::PyOverflowError::new_err("range bound overflows int64");
    let (start, stop) = match range {
        PgRange::Empty => (0, 0),
        PgRange::NonEmpty { lower, upper } => {
            let start = match lower {
                Bound::Included(value) => value,
                Bound::Excluded(value) => value.checked_add(1).ok_or_else(overflow)?,
                Bound::Unbounded => return Err(unbounded_range_error()),
            };
            let stop = match upper {
                Bound::Included(value) => value.checked_add(1).ok_or_else(overflow)?,
                Bound::Excluded(value) => value,
                Bound::Unbounded => return Err(unbounded_range_error()),
            };
            (start, stop)
        }
    };
    let start = isize::try_from(start)
        .map_err(|e| pyo3::exceptions::PyOverflowError::new_err(e.to_string()))?;
    let stop = isize::try_from(stop)
        .map_err(|e| pyo3::exceptions::PyOverflowError::new_err(e.to_string()))?;
    Ok(PyRange::new(py, start, stop)?.into_any().unbind())
}

fn inet_to_python(py: Python<'_>, (address, prefix_length): (IpAddr, u8)) -> PyResult<Py<PyAny>> {
    let interface = match address {
        IpAddr::V4(_) if prefix_length == 32 => return address.into_py_any(py),
        IpAddr::V6(_) if prefix_length == 128 => return address.into_py_any(py),
        IpAddr::V4(address) => {
            get_ipv4_interface_class(py)?.call1(((address.to_bits(), prefix_length),))?
        }
        IpAddr::V6(address) => {
            get_ipv6_interface_class(py)?.call1(((address.to_bits(), prefix_length),))?
        }
    };
    Ok(interface.unbind())
}

fn cidr_to_python(py: Python<'_>, (address, prefix_length): (IpAddr, u8)) -> PyResult<Py<PyAny>> {
    let network = match address {
        IpAddr::V4(address) => {
            get_ipv4_network_class(py)?.call1(((address.to_bits(), prefix_length),))?
        }
        IpAddr::V6(address) => {
            get_ipv6_network_class(py)?.call1(((address.to_bits(), prefix_length),))?
        }
    };
    Ok(network.unbind())
}

fn mac_address_to_string<const N: usize>(address: [u8; N]) -> String {
    address.map(|octet| format!("{octet:02x}")).join(":")
}

struct ArrayElement<'a> {
    oid: Oid,
    bytes: Option<&'a [u8]>,
}

impl<'a> FromWireValue<'a> for ArrayElement<'a> {
    fn from_null(oid: Oid) -> Result<Self, ValueDecodeError> {
        Ok(Self { oid, bytes: None })
    }

    fn from_text(
        oid: Oid,
        bytes: &'a [u8],
        _context: &ConnContext,
    ) -> Result<Self, ValueDecodeError> {
        Ok(Self {
            oid,
            bytes: Some(bytes),
        })
    }

    fn from_binary(
        oid: Oid,
        bytes: &'a [u8],
        _context: &ConnContext,
    ) -> Result<Self, ValueDecodeError> {
        Ok(Self {
            oid,
            bytes: Some(bytes),
        })
    }
}

fn array_to_python(
    py: Python<'_>,
    format: DataFormat,
    array: PgArray<ArrayElement<'_>>,
    context: &ConnContext,
) -> PyResult<Py<PyAny>> {
    if array.elements().is_empty() {
        return PyList::empty(py).into_py_any(py);
    }
    let mut values = array
        .elements()
        .iter()
        .map(|element| match element.bytes {
            None => Ok(py.None()),
            Some(bytes) => decode_to_python(py, format, element.oid, bytes, context),
        })
        .collect::<PyResult<Vec<_>>>()?;
    for &axis_length in array.shape().iter().skip(1).rev() {
        values = values
            .chunks(axis_length)
            .map(|chunk| PyList::new(py, chunk)?.into_py_any(py))
            .collect::<PyResult<Vec<_>>>()?;
    }
    PyList::new(py, values)?.into_py_any(py)
}

fn unbounded_range_error() -> PyErr {
    value_error("unbounded range cannot be converted to Python range")
}
