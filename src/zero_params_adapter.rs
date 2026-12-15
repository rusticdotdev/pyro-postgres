//! Adapter to convert Python parameter values to `PostgreSQL` wire format.

use std::sync::Arc;

use time::{OffsetDateTime, PrimitiveDateTime};
use zero_postgres::conversion::{PgRange, ToParams, ToWireValue};
use zero_postgres::protocol::types::{Oid, oid};
use zero_postgres::{ConnContext, ConversionReason, ParamsEncodeError, ValueEncodeError};

use crate::params::Params;
use crate::value::Value;

/// Adapter that wraps Python params for use with zero-postgres
pub struct ParamsAdapter<'a> {
    params: &'a Params,
    batch_natural_oids: Option<Arc<[Oid]>>,
}

impl<'a> ParamsAdapter<'a> {
    pub fn new(params: &'a Params) -> Self {
        Self {
            params,
            batch_natural_oids: None,
        }
    }

    /// Wrap the rows of a batch, taking each column's natural OID from its first non-NULL value.
    pub fn for_batch(params_list: &'a [Params]) -> Vec<Self> {
        let column_count = params_list.first().map_or(0, |params| params.0.len());
        let batch_natural_oids: Arc<[Oid]> = (0..column_count)
            .map(|column| {
                params_list
                    .iter()
                    .filter_map(|params| params.0.get(column))
                    .map(natural_oid)
                    .find(|&natural_oid| natural_oid != 0)
                    .unwrap_or(0)
            })
            .collect();
        params_list
            .iter()
            .map(|params| Self {
                params,
                batch_natural_oids: Some(Arc::clone(&batch_natural_oids)),
            })
            .collect()
    }
}

impl ToParams for ParamsAdapter<'_> {
    fn param_count(&self) -> usize {
        self.params.0.len()
    }

    fn natural_oids(&self, _context: &ConnContext) -> Result<Vec<Oid>, ParamsEncodeError> {
        Ok(match &self.batch_natural_oids {
            Some(natural_oids) => natural_oids.to_vec(),
            None => self.params.0.iter().map(natural_oid).collect(),
        })
    }

    fn encode(
        &self,
        target_oids: &[Oid],
        buf: &mut Vec<u8>,
        context: &ConnContext,
    ) -> Result<(), ParamsEncodeError> {
        for (index, (value, &target_oid)) in
            self.params.0.iter().zip(target_oids.iter()).enumerate()
        {
            encode_value(value, target_oid, buf, context)
                .map_err(|source| ParamsEncodeError::Parameter { index, source })?;
        }
        Ok(())
    }
}

/// Get the natural OID for a Python value.
fn natural_oid(value: &Value) -> Oid {
    match value {
        Value::NULL => 0, // Unknown/NULL
        Value::Bool(_) => oid::BOOL,
        Value::Int(_) | Value::UInt(_) => oid::INT8,
        Value::Float(_) => oid::FLOAT4,
        Value::Double(_) => oid::FLOAT8,
        Value::Str(_) => oid::TEXT,
        Value::Bytes(_) => oid::BYTEA,
        Value::Date(_) => oid::DATE,
        Value::Time(_) => oid::TIME,
        Value::Timestamp(_) => oid::TIMESTAMP,
        Value::TimestampTz(_) => oid::TIMESTAMPTZ,
        Value::Interval(_) => oid::INTERVAL,
        Value::Uuid(_) => oid::UUID,
        Value::Json(_) => oid::JSON,
        Value::Jsonb(_) => oid::JSONB,
        Value::Decimal(_) => oid::NUMERIC,
        Value::Range(_, _) => oid::INT8RANGE,
    }
}

/// Encode a Python Value for a target OID.
fn encode_value(
    value: &Value,
    target_oid: Oid,
    buf: &mut Vec<u8>,
    context: &ConnContext,
) -> Result<(), ValueEncodeError> {
    match value {
        Value::NULL => None::<i64>.encode(target_oid, buf, context),
        Value::Bool(v) => v.encode(target_oid, buf, context),
        Value::Int(v) => v.encode(target_oid, buf, context),
        Value::UInt(v) => v.encode(target_oid, buf, context),
        Value::Float(v) => v.encode(target_oid, buf, context),
        Value::Double(v) => v.encode(target_oid, buf, context),
        Value::Str(s) => s.encode(target_oid, buf, context),
        Value::Json(s) | Value::Jsonb(s) => s.encode(target_oid, buf, context),
        Value::Bytes(b) => ToWireValue::encode(&**b, target_oid, buf, context),
        Value::Date(v) => v.encode(target_oid, buf, context),
        Value::Time(v) => v.encode(target_oid, buf, context),
        Value::Timestamp(v) => match target_oid {
            oid::TIMESTAMPTZ => Err(ValueEncodeError::new::<PrimitiveDateTime>(
                target_oid,
                ConversionReason::TypeMismatch(
                    "naive datetime cannot be sent as timestamptz; set its tzinfo",
                ),
            )),
            _ => v.encode(target_oid, buf, context),
        },
        Value::TimestampTz(v) => match target_oid {
            oid::TIMESTAMP => Err(ValueEncodeError::new::<OffsetDateTime>(
                target_oid,
                ConversionReason::TypeMismatch(
                    "timezone-aware datetime cannot be sent as timestamp; remove its tzinfo or use timestamptz",
                ),
            )),
            _ => v.encode(target_oid, buf, context),
        },
        Value::Interval(v) => v.encode(target_oid, buf, context),
        Value::Uuid(v) => v.encode(target_oid, buf, context),
        Value::Decimal(s) => match target_oid {
            oid::NUMERIC => s.encode(target_oid, buf, context),
            _ => Err(ValueEncodeError::type_mismatch::<str>(target_oid)),
        },
        Value::Range(start, stop) if start >= stop => {
            PgRange::<i64>::Empty.encode(target_oid, buf, context)
        }
        Value::Range(start, stop) => (*start..*stop).encode(target_oid, buf, context),
    }
}
