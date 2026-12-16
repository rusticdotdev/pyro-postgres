"""Tests for async data type handling."""

import datetime
from decimal import Decimal
from ipaddress import (
    IPv4Address,
    IPv4Interface,
    IPv4Network,
    IPv6Address,
    IPv6Interface,
    IPv6Network,
)
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from pyro_postgres import BitString
from pyro_postgres.async_ import Conn
from pyro_postgres.error import PostgresError, PythonObjectCreationError

from ..conftest import get_test_db_url


class TestAsyncIntegerTypes:
    """Test async integer type handling."""

    @pytest.mark.asyncio
    async def test_smallint(self):
        """Test SMALLINT (int2)."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 32767::smallint")
        assert result[0] == 32767
        await conn.close()

    @pytest.mark.asyncio
    async def test_integer(self):
        """Test INTEGER (int4)."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 2147483647::integer")
        assert result[0] == 2147483647
        await conn.close()

    @pytest.mark.asyncio
    async def test_bigint(self):
        """Test BIGINT (int8)."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 9223372036854775807::bigint")
        assert result[0] == 9223372036854775807
        await conn.close()

    @pytest.mark.asyncio
    async def test_negative_integers(self):
        """Test negative integers."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT -42::integer")
        assert result[0] == -42
        await conn.close()

    @pytest.mark.asyncio
    async def test_integer_param(self):
        """Test integer as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::integer", (42,))
        assert result[0] == 42
        await conn.close()

    @pytest.mark.asyncio
    async def test_bigint_param(self):
        """Test bigint as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::bigint", (9223372036854775807,))
        assert result[0] == 9223372036854775807
        await conn.close()


class TestAsyncFloatingPointTypes:
    """Test async floating point type handling."""

    @pytest.mark.asyncio
    async def test_real(self):
        """Test REAL (float4)."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 3.14::real")
        assert abs(result[0] - 3.14) < 0.001
        await conn.close()

    @pytest.mark.asyncio
    async def test_double_precision(self):
        """Test DOUBLE PRECISION (float8)."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 3.141592653589793::double precision")
        assert abs(result[0] - 3.141592653589793) < 0.0000001
        await conn.close()

    @pytest.mark.asyncio
    async def test_float_param(self):
        """Test float as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::double precision", (3.14,))
        assert abs(result[0] - 3.14) < 0.001
        await conn.close()

    @pytest.mark.asyncio
    async def test_negative_float(self):
        """Test negative float."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT -3.14::double precision")
        assert abs(result[0] - (-3.14)) < 0.001
        await conn.close()


class TestAsyncStringTypes:
    """Test async string type handling."""

    @pytest.mark.asyncio
    async def test_text(self):
        """Test TEXT type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 'hello world'::text")
        assert result[0] == "hello world"
        await conn.close()

    @pytest.mark.asyncio
    async def test_varchar(self):
        """Test VARCHAR type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 'hello'::varchar(255)")
        assert result[0] == "hello"
        await conn.close()

    @pytest.mark.asyncio
    async def test_char(self):
        """Test CHAR type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 'a'::char(1)")
        assert result[0] == "a"
        await conn.close()

    @pytest.mark.asyncio
    async def test_empty_string(self):
        """Test empty string."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT ''::text")
        assert result[0] == ""
        await conn.close()

    @pytest.mark.asyncio
    async def test_unicode_string(self):
        """Test Unicode string."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 'こんにちは'::text")
        assert result[0] == "こんにちは"
        await conn.close()

    @pytest.mark.asyncio
    async def test_string_param(self):
        """Test string as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::text", ("hello",))
        assert result[0] == "hello"
        await conn.close()

    @pytest.mark.asyncio
    async def test_unicode_param(self):
        """Test Unicode as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::text", ("日本語",))
        assert result[0] == "日本語"
        await conn.close()


class TestAsyncBooleanType:
    """Test async boolean type handling."""

    @pytest.mark.asyncio
    async def test_true(self):
        """Test TRUE value."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT TRUE")
        assert result[0] is True
        await conn.close()

    @pytest.mark.asyncio
    async def test_false(self):
        """Test FALSE value."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT FALSE")
        assert result[0] is False
        await conn.close()

    @pytest.mark.asyncio
    async def test_bool_param_true(self):
        """Test boolean True as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::boolean", (True,))
        assert result[0] is True
        await conn.close()

    @pytest.mark.asyncio
    async def test_bool_param_false(self):
        """Test boolean False as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::boolean", (False,))
        assert result[0] is False
        await conn.close()


class TestAsyncBinaryTypes:
    """Test async binary type handling."""

    @pytest.mark.asyncio
    async def test_bytea(self):
        """Test BYTEA type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT '\\x48454c4c4f'::bytea")
        assert result[0] == b"HELLO"
        await conn.close()

    @pytest.mark.asyncio
    async def test_bytea_param(self):
        """Test bytes as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::bytea", (b"hello",))
        assert result[0] == b"hello"
        await conn.close()

    @pytest.mark.asyncio
    async def test_empty_bytea(self):
        """Test empty bytea."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT ''::bytea")
        assert result[0] == b""
        await conn.close()


class TestAsyncDateTimeTypes:
    """Test async date/time type handling."""

    @pytest.mark.asyncio
    async def test_date(self):
        """Test DATE type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT '2024-01-15'::date")
        assert result[0] == datetime.date(2024, 1, 15)
        await conn.close()

    @pytest.mark.asyncio
    async def test_time(self):
        """Test TIME type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT '14:30:00'::time")
        assert result[0] == datetime.time(14, 30, 0)
        await conn.close()

    @pytest.mark.asyncio
    async def test_time_with_microseconds(self):
        """Test TIME with microseconds."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT '14:30:00.123456'::time")
        assert result[0] == datetime.time(14, 30, 0, 123456)
        await conn.close()

    @pytest.mark.asyncio
    async def test_timestamp(self):
        """Test TIMESTAMP type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT '2024-01-15 14:30:00'::timestamp")
        assert result[0] == datetime.datetime(2024, 1, 15, 14, 30, 0)
        await conn.close()

    @pytest.mark.asyncio
    async def test_timestamp_with_microseconds(self):
        """Test TIMESTAMP with microseconds."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first(
            "SELECT '2024-01-15 14:30:00.123456'::timestamp"
        )
        assert result[0] == datetime.datetime(2024, 1, 15, 14, 30, 0, 123456)
        await conn.close()

    @pytest.mark.asyncio
    async def test_date_param(self):
        """Test date as parameter."""
        conn = await Conn.new(get_test_db_url())
        d = datetime.date(2024, 1, 15)
        result = await conn.exec_first("SELECT $1::date", (d,))
        assert result[0] == d
        await conn.close()

    @pytest.mark.asyncio
    async def test_time_param(self):
        """Test time as parameter."""
        conn = await Conn.new(get_test_db_url())
        t = datetime.time(14, 30, 0)
        result = await conn.exec_first("SELECT $1::time", (t,))
        assert result[0] == t
        await conn.close()

    @pytest.mark.asyncio
    async def test_datetime_param(self):
        """Test datetime as parameter."""
        conn = await Conn.new(get_test_db_url())
        dt = datetime.datetime(2024, 1, 15, 14, 30, 0)
        result = await conn.exec_first("SELECT $1::timestamp", (dt,))
        assert result[0] == dt
        await conn.close()

    @pytest.mark.asyncio
    async def test_timedelta_param(self):
        """Test timedelta as parameter (interval)."""
        conn = await Conn.new(get_test_db_url())
        td = datetime.timedelta(days=5, hours=3, minutes=30)
        result = await conn.exec_first("SELECT $1::interval", (td,))
        # Result is a timedelta
        assert isinstance(result[0], datetime.timedelta)
        await conn.close()


class TestAsyncNumericTypes:
    """Test async numeric/decimal type handling."""

    @pytest.mark.asyncio
    async def test_numeric(self):
        """Test NUMERIC type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 123.456::numeric")
        assert result[0] == Decimal("123.456")
        await conn.close()

    @pytest.mark.asyncio
    async def test_numeric_high_precision(self):
        """Test NUMERIC with high precision."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first(
            "SELECT 12345678901234567890.12345678901234567890::numeric"
        )
        assert isinstance(result[0], Decimal)
        await conn.close()

    @pytest.mark.asyncio
    async def test_decimal_param(self):
        """Test Decimal as parameter."""
        conn = await Conn.new(get_test_db_url())
        d = Decimal("123.456")
        result = await conn.exec_first("SELECT $1::numeric", (d,))
        assert result[0] == d
        await conn.close()


class TestAsyncUUIDType:
    """Test async UUID type handling."""

    @pytest.mark.asyncio
    async def test_uuid(self):
        """Test UUID type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first(
            "SELECT 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11'::uuid"
        )
        assert result[0] == UUID("a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11")
        await conn.close()

    @pytest.mark.asyncio
    async def test_uuid_param(self):
        """Test UUID as parameter."""
        conn = await Conn.new(get_test_db_url())
        u = UUID("a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11")
        result = await conn.exec_first("SELECT $1::uuid", (u,))
        assert result[0] == u
        await conn.close()


class TestAsyncJSONTypes:
    """Test async JSON type handling."""

    @pytest.mark.asyncio
    async def test_json(self):
        """Test JSON type returns string."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first('SELECT \'{"key": "value"}\'::json')
        assert isinstance(result[0], str)
        assert "key" in result[0]
        await conn.close()

    @pytest.mark.asyncio
    async def test_jsonb(self):
        """Test JSONB type returns string."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first('SELECT \'{"key": "value"}\'::jsonb')
        assert isinstance(result[0], str)
        assert "key" in result[0]
        await conn.close()

    @pytest.mark.asyncio
    async def test_json_array_param(self):
        """Test list as JSON parameter using Jsonb wrapper."""
        from pyro_postgres import Jsonb

        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::jsonb", (Jsonb([1, 2, 3]),))
        assert isinstance(result[0], str)
        await conn.close()

    @pytest.mark.asyncio
    async def test_json_dict_param(self):
        """Test dict as JSON parameter using Jsonb wrapper."""
        from pyro_postgres import Jsonb

        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::jsonb", (Jsonb({"key": "value"}),))
        assert isinstance(result[0], str)
        await conn.close()


class TestAsyncNullValues:
    """Test async NULL value handling."""

    @pytest.mark.asyncio
    async def test_null_result(self):
        """Test NULL in result."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT NULL::integer")
        assert result[0] is None
        await conn.close()

    @pytest.mark.asyncio
    async def test_null_param(self):
        """Test NULL as parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::integer IS NULL", (None,))
        assert result[0] is True
        await conn.close()

    @pytest.mark.asyncio
    async def test_null_in_different_types(self):
        """Test NULL for different types."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first(
            "SELECT NULL::text, NULL::integer, NULL::boolean, NULL::date"
        )
        assert result[0] is None
        assert result[1] is None
        assert result[2] is None
        assert result[3] is None
        await conn.close()


class TestAsyncSpecialValues:
    """Test async special value handling."""

    @pytest.mark.asyncio
    async def test_oid(self):
        """Test OID type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 12345::oid")
        assert result[0] == 12345
        await conn.close()

    @pytest.mark.asyncio
    async def test_name(self):
        """Test NAME type."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first("SELECT 'pg_catalog'::name")
        assert result[0] == "pg_catalog"
        await conn.close()


class TestAsyncRangeTypes:
    """Test async int4range/int8range handling."""

    @pytest.mark.asyncio
    async def test_int8range_param(self):
        """Test range as int8range parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first("SELECT $1::int8range", (range(1, 10),))
        assert result[0] == range(1, 10)
        result = await conn.exec_first(
            "SELECT $1::int8range", (range(-(2**63), 2**63 - 1),)
        )
        assert result[0] == range(-(2**63), 2**63 - 1)
        await conn.close()

    @pytest.mark.asyncio
    async def test_int4range_param(self):
        """Test range as int4range parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first(
            await conn.prepare("SELECT $1::int4range"), (range(1, 10),)
        )
        assert result[0] == range(1, 10)
        result = await conn.exec_first(
            await conn.prepare("SELECT $1::int4range"), (range(-(2**31), 2**31 - 1),)
        )
        assert result[0] == range(-(2**31), 2**31 - 1)
        await conn.close()

    @pytest.mark.asyncio
    async def test_empty_range_param(self):
        """Test range with start >= stop as empty range parameter."""
        conn = await Conn.new(get_test_db_url())
        for cast in ("int4range", "int8range"):
            for value in (range(5, 1), range(3, 3)):
                result = await conn.exec_first(
                    await conn.prepare(f"SELECT isempty($1::{cast}), $1::{cast}"),
                    (value,),
                )
                assert result[0] is True
                assert result[1] == range(0)
        await conn.close()

    @pytest.mark.asyncio
    async def test_range_step_rejected(self):
        """Test range with step != 1 raises ValueError."""
        conn = await Conn.new(get_test_db_url())
        for value in (range(0, 10, 2), range(10, 0, -1)):
            with pytest.raises(ValueError):
                await conn.exec_first("SELECT $1::int8range", (value,))
        result = await conn.exec_first("SELECT $1::int8range", (range(1, 2),))
        assert result[0] == range(1, 2)
        await conn.close()

    @pytest.mark.asyncio
    async def test_int4range_overflow(self):
        """Test int4range bound outside int32 raises and connection stays usable."""
        conn = await Conn.new(get_test_db_url())
        for value in (range(2**31), range(-(2**31) - 1, 0)):
            with pytest.raises(PostgresError, match="value overflow"):
                await conn.exec_first(
                    await conn.prepare("SELECT $1::int4range"), (value,)
                )
            result = await conn.query_first("SELECT 1")
            assert result[0] == 1
        for cast in ("int4range", "int8range"):
            for value in (range(2**63), range(-(2**63) - 1, 0), range(2**70)):
                with pytest.raises(OverflowError):
                    await conn.exec_first(
                        await conn.prepare(f"SELECT $1::{cast}"), (value,)
                    )
                result = await conn.query_first("SELECT 1")
                assert result[0] == 1
        result = await conn.exec_first(
            await conn.prepare("SELECT $1::int4range"), (range(1, 3),)
        )
        assert result[0] == range(1, 3)
        await conn.close()

    @pytest.mark.asyncio
    async def test_range_text_result(self):
        """Test range results decoded from text format."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.query_first(
            "SELECT '[1,5)'::int4range, '(1,5]'::int8range, '[1,5]'::int4range,"
            " 'empty'::int4range, 'empty'::int8range, NULL::int4range"
        )
        assert result == (
            range(1, 5),
            range(2, 6),
            range(1, 6),
            range(0),
            range(0),
            None,
        )
        await conn.close()

    @pytest.mark.asyncio
    async def test_range_binary_result(self):
        """Test range results decoded from binary format."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first(
            "SELECT '[1,5)'::int4range, '(1,5]'::int8range, '[1,5]'::int4range,"
            " 'empty'::int4range, 'empty'::int8range, NULL::int4range"
        )
        assert result == (
            range(1, 5),
            range(2, 6),
            range(1, 6),
            range(0),
            range(0),
            None,
        )
        await conn.close()

    @pytest.mark.asyncio
    async def test_unbounded_range_rejected(self):
        """Test unbounded range results raise PythonObjectCreationError."""
        conn = await Conn.new(get_test_db_url())
        for sql in (
            "SELECT '[1,)'::int4range",
            "SELECT '(,5)'::int8range",
            "SELECT '(,)'::int4range",
        ):
            for method in ("query_first", "exec_first", "query", "exec"):
                with pytest.raises(PythonObjectCreationError, match="unbounded range"):
                    await getattr(conn, method)(sql)
                result = await conn.query_first("SELECT 1")
                assert result == (1,)
        result = await conn.exec_first(
            await conn.prepare("SELECT $1::int4range"), (range(1, 2),)
        )
        assert result[0] == range(1, 2)
        await conn.close()

    @pytest.mark.asyncio
    async def test_range_table_roundtrip(self):
        """Test range round-trip through an int8range column."""
        conn = await Conn.new(get_test_db_url())
        await conn.query_drop("CREATE TEMP TABLE range_test (id int, r int8range)")
        values = [range(1, 10), range(-5, 5), range(7, 2), range(-(2**40), 2**40)]
        for i, value in enumerate(values):
            await conn.exec_drop(
                "INSERT INTO range_test VALUES ($1, $2::int8range)", (i, value)
            )
        rows = await conn.query("SELECT r FROM range_test ORDER BY id")
        assert [row[0] for row in rows] == [
            range(1, 10),
            range(-5, 5),
            range(0),
            range(-(2**40), 2**40),
        ]
        rows = await conn.exec("SELECT r FROM range_test ORDER BY id")
        assert rows[0][0] == range(1, 10)
        await conn.close()

    @pytest.mark.asyncio
    async def test_range_contains(self):
        """Test range containment operator with range parameter."""
        conn = await Conn.new(get_test_db_url())
        result = await conn.exec_first(
            await conn.prepare("SELECT 3 <@ $1::int4range"), (range(10),)
        )
        assert result[0] is True
        result = await conn.exec_first(
            await conn.prepare("SELECT 10 <@ $1::int4range"), (range(10),)
        )
        assert result[0] is False
        await conn.close()


class TestAsyncTypeConversions:
    """Test async conversions that agree between text and binary results."""

    @pytest.mark.asyncio
    async def test_numeric_text_and_binary(self):
        """Test NUMERIC values across digit group boundaries."""
        conn = await Conn.new(get_test_db_url())
        for text in (
            "0",
            "0.00",
            "10000.00",
            "100000.0",
            "1000000000000",
            "100.50",
            "0.00001",
            "0.00000000000000000001",
            "-0.00012",
            "-12345678901234567890.12345678901234567890",
        ):
            for method in ("query_first", "exec_first"):
                result = await getattr(conn, method)(f"SELECT '{text}'::numeric")
                assert str(result[0]) == str(Decimal(text))
        await conn.close()

    @pytest.mark.asyncio
    async def test_numeric_special_values(self):
        """Test NUMERIC NaN and infinities."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            result = await getattr(conn, method)(
                "SELECT 'NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric"
            )
            assert result[0].is_nan()
            assert result[1:] == (Decimal("Infinity"), Decimal("-Infinity"))
        await conn.close()

    @pytest.mark.asyncio
    async def test_number_params_to_numeric(self):
        """Test float and Decimal parameters for NUMERIC."""
        conn = await Conn.new(get_test_db_url())
        for value, expected in (
            (1.5, Decimal("1.5")),
            (0.1, Decimal("0.1")),
            (Decimal("10000.00"), Decimal("10000.00")),
            (Decimal("1E-20"), Decimal("1E-20")),
        ):
            result = await conn.exec_first("SELECT $1::numeric", (value,))
            assert result[0] == expected
        await conn.close()

    @pytest.mark.asyncio
    async def test_int_param_to_float(self):
        """Test int parameter for DOUBLE PRECISION."""
        conn = await Conn.new(get_test_db_url())
        assert await conn.exec_first(await conn.prepare("SELECT $1::float8"), (5,)) == (
            5.0,
        )
        with pytest.raises(PostgresError, match="not exactly representable"):
            await conn.exec_first(await conn.prepare("SELECT $1::float8"), (2**53 + 1,))
        await conn.close()

    @pytest.mark.asyncio
    async def test_param_type_mismatch_rejected(self):
        """Test parameters are rejected for types zero-postgres does not accept."""
        conn = await Conn.new(get_test_db_url())
        for value, casts in (
            (True, ("int2", "int4", "int8", "numeric", "text")),
            (5, ("numeric", "text", "bool")),
            (2**64 - 1, ("numeric", "text")),
            (b"abc", ("text", "varchar", "json", "jsonb", "uuid", "int4")),
            (Decimal(1), ("int4", "float8", "text")),
            (UUID(int=1), ("text", "bytea")),
            (range(1, 5), ("text", "int4")),
        ):
            for cast in casts:
                with pytest.raises(PostgresError, match="type mismatch"):
                    await conn.exec_first(
                        await conn.prepare(f"SELECT $1::{cast}"), (value,)
                    )
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_int_beyond_64_bits_rejected(self):
        """Test int parameters outside the i64 and u64 ranges raise."""
        conn = await Conn.new(get_test_db_url())
        for value in (2**64, -(2**63) - 1):
            for cast in ("int8", "numeric", "text"):
                with pytest.raises(OverflowError):
                    await conn.exec_first(f"SELECT $1::{cast}", (value,))
        await conn.close()

    @pytest.mark.asyncio
    async def test_large_oid(self):
        """Test OID above the int32 range."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            result = await getattr(conn, method)("SELECT 3000000000::oid")
            assert result[0] == 3000000000
        await conn.close()

    @pytest.mark.asyncio
    async def test_char(self):
        """Test "char" type."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            result = await getattr(conn, method)("SELECT 'a'::\"char\"")
            assert result[0] == "a"
        await conn.close()

    @pytest.mark.asyncio
    async def test_unknown_type(self):
        """Test a type without a Python counterpart is returned undecoded."""
        conn = await Conn.new(get_test_db_url())
        assert await conn.query_first("SELECT '(1,2)'::point") == ("(1,2)",)
        result = await conn.exec_first("SELECT '(1,2)'::point")
        assert isinstance(result[0], bytes)
        await conn.close()

    @pytest.mark.asyncio
    async def test_timetz_rejected(self):
        """Test TIMETZ raises in both formats and as a parameter."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            with pytest.raises(PythonObjectCreationError, match="cast it to text"):
                await getattr(conn, method)("SELECT '01:02:03.5+09'::timetz")
        with pytest.raises(PostgresError, match="type mismatch"):
            await conn.exec_first(
                await conn.prepare("SELECT $1::timetz"), (datetime.time(1, 2, 3),)
            )
        result = await conn.exec_first("SELECT '01:02:03.5+09'::timetz::text")
        assert result == ("01:02:03.5+09",)
        await conn.close()

    @pytest.mark.asyncio
    async def test_time_with_tzinfo_rejected(self):
        """Test datetime.time with tzinfo raises."""
        conn = await Conn.new(get_test_db_url())
        for tzinfo in (datetime.UTC, ZoneInfo("Asia/Seoul")):
            value = datetime.time(1, 2, 3, tzinfo=tzinfo)
            for cast in ("time", "timetz"):
                with pytest.raises(ValueError, match="remove its tzinfo"):
                    await conn.exec_first(f"SELECT $1::{cast}", (value,))
            async with conn.pipeline() as p:
                with pytest.raises(ValueError, match="remove its tzinfo"):
                    p.exec("SELECT $1", (value,))
        await conn.close()


class TestAsyncTimestamps:
    """Test async timestamp and timestamptz handling."""

    @pytest.mark.asyncio
    async def test_timestamp_text_and_binary(self):
        """Test TIMESTAMP before 2000 and at the limits of datetime."""
        conn = await Conn.new(get_test_db_url())
        for value in (
            datetime.datetime(1999, 12, 31, 23, 0),
            datetime.datetime(1969, 7, 20, 20, 17, 40, 123456),
            datetime.datetime.min,
            datetime.datetime.max,
        ):
            for method in ("query_first", "exec_first"):
                result = await getattr(conn, method)(f"SELECT '{value}'::timestamp")
                assert result[0] == value
            assert await conn.exec_first("SELECT $1::timestamp", (value,)) == (value,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_timestamptz_text_and_binary(self):
        """Test TIMESTAMPTZ is returned as a UTC datetime."""
        conn = await Conn.new(get_test_db_url())
        await conn.query_drop("SET TimeZone = 'Asia/Seoul'")
        for value in (
            datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC),
            datetime.datetime(1999, 12, 31, 23, 0, tzinfo=datetime.UTC),
            datetime.datetime(9999, 12, 31, tzinfo=datetime.UTC),
            datetime.datetime.max.replace(tzinfo=datetime.UTC),
        ):
            for method in ("query_first", "exec_first"):
                result = await getattr(conn, method)(f"SELECT '{value}'::timestamptz")
                assert result[0] == value
                assert result[0].tzinfo is datetime.UTC
            assert await conn.exec_first("SELECT $1::timestamptz", (value,)) == (value,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_aware_datetime_param(self):
        """Test aware datetime parameters keep their instant."""
        conn = await Conn.new(get_test_db_url())
        seoul = datetime.timezone(datetime.timedelta(hours=9))
        new_york = ZoneInfo("America/New_York")
        for value, expected in (
            (datetime.datetime(2020, 1, 1, tzinfo=seoul), "2019-12-31 15:00:00"),
            (
                datetime.datetime(2020, 1, 1, tzinfo=ZoneInfo("Asia/Seoul")),
                "2019-12-31 15:00:00",
            ),
            (
                datetime.datetime(2020, 11, 1, 1, 30, tzinfo=new_york),
                "2020-11-01 05:30:00",
            ),
            (
                datetime.datetime(2020, 11, 1, 1, 30, fold=1, tzinfo=new_york),
                "2020-11-01 06:30:00",
            ),
        ):
            result = await conn.exec_first(
                "SELECT ($1::timestamptz AT TIME ZONE 'UTC')::text", (value,)
            )
            assert result[0] == expected
            async with conn.pipeline() as p:
                p.exec("SELECT ($1 AT TIME ZONE 'UTC')::text", (value,))
                p.sync()
                assert await p.read_first() == (expected,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_datetime_param_awareness_mismatch(self):
        """Test naive and aware datetimes are rejected for the other type."""
        conn = await Conn.new(get_test_db_url())
        naive = datetime.datetime(2020, 1, 1)
        aware = naive.replace(tzinfo=datetime.UTC)
        with pytest.raises(PostgresError, match="naive datetime cannot be sent"):
            await conn.exec_first(
                await conn.prepare("SELECT $1::timestamptz"), (naive,)
            )
        with pytest.raises(PostgresError, match="timezone-aware datetime cannot"):
            await conn.exec_first(await conn.prepare("SELECT $1::timestamp"), (aware,))
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_infinite_date_rejected(self):
        """Test infinite dates and timestamps raise instead of returning a date."""
        conn = await Conn.new(get_test_db_url())
        for cast in ("date", "timestamp", "timestamptz"):
            for value in ("infinity", "-infinity"):
                for method in ("query_first", "exec_first"):
                    with pytest.raises(PythonObjectCreationError):
                        await getattr(conn, method)(f"SELECT '{value}'::{cast}")
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_date_time_domain_param_rejected(self):
        """Test date/time parameters for domain columns need a cast to the base type."""
        conn = await Conn.new(get_test_db_url())
        await conn.query_drop("CREATE DOMAIN pg_temp.day AS date")
        await conn.query_drop("CREATE DOMAIN pg_temp.moment AS timestamptz")
        await conn.query_drop(
            "CREATE TEMP TABLE domain_test (d pg_temp.day, m pg_temp.moment)"
        )
        day = datetime.date(2020, 1, 1)
        moment = datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC)
        for column, value in (
            ("d", day),
            ("m", moment),
            ("m", moment.replace(tzinfo=None)),
        ):
            with pytest.raises(PostgresError, match="type mismatch"):
                await conn.exec_drop(
                    await conn.prepare(
                        f"INSERT INTO domain_test ({column}) VALUES ($1)"
                    ),
                    (value,),
                )
        await conn.exec_drop(
            "INSERT INTO domain_test VALUES ($1::date, $2::timestamptz)", (day, moment)
        )
        assert await conn.query("SELECT d, m FROM domain_test") == [(day, moment)]
        await conn.close()


class TestAsyncIntervals:
    """Test async interval handling."""

    @pytest.mark.asyncio
    async def test_interval_binary_result(self):
        """Test INTERVAL values are converted exactly."""
        conn = await Conn.new(get_test_db_url())
        for text, expected in (
            (
                "1 day 02:03:04.000005",
                datetime.timedelta(
                    days=1, hours=2, minutes=3, seconds=4, microseconds=5
                ),
            ),
            ("-1 day -00:00:00.000001", datetime.timedelta(days=-1, microseconds=-1)),
            ("-00:00:00.5", datetime.timedelta(milliseconds=-500)),
            ("1 day -01:00:00", datetime.timedelta(hours=23)),
            ("100000000:00:00", datetime.timedelta(hours=100000000)),
        ):
            assert await conn.exec_first(f"SELECT '{text}'::interval") == (expected,)
            result = await conn.exec_first("SELECT $1::interval", (expected,))
            assert result[0] == expected
        await conn.close()

    @pytest.mark.asyncio
    async def test_interval_with_months_rejected(self):
        """Test INTERVAL with months raises."""
        conn = await Conn.new(get_test_db_url())
        with pytest.raises(PythonObjectCreationError, match="with 13 months"):
            await conn.exec_first("SELECT '1 year 1 month 2 days'::interval")
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_interval_text_result_rejected(self):
        """Test INTERVAL in text format raises."""
        conn = await Conn.new(get_test_db_url())
        with pytest.raises(PythonObjectCreationError, match="use exec"):
            await conn.query_first("SELECT '1 day'::interval")
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()


class TestAsyncBitStrings:
    """Test BIT and VARBIT results."""

    @pytest.mark.asyncio
    async def test_bit_string_result(self):
        """Test BitString accessors for values from both formats."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for cast, text, raw in (
                ("bit(3)", "101", b"\xa0"),
                ("bit(8)", "10100000", b"\xa0"),
                ("varbit", "", b""),
                ("varbit", "0", b"\x00"),
                ("varbit", "1" * 8, b"\xff"),
                ("varbit", "0" * 8 + "1", b"\x00\x80"),
                ("varbit", "10" * 5000, b"\xaa" * 1250),
            ):
                (value,) = await getattr(conn, method)(f"SELECT B'{text}'::{cast}")
                assert isinstance(value, BitString)
                assert str(value) == text
                assert repr(value) == f"BitString('{text}')"
                assert bytes(value) == raw
                assert len(value) == len(text)
                assert [value.get(i) for i in range(len(text))] == [
                    bit == "1" for bit in text
                ]
            assert await getattr(conn, method)("SELECT NULL::bit(3)") == (None,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_bit_string_get_out_of_range(self):
        """Test get() past the bit length, including padding bits, returns None."""
        conn = await Conn.new(get_test_db_url())
        (value,) = await conn.exec_first("SELECT B'101'")
        for bit_index in (3, 7, 8, 2**32):
            assert value.get(bit_index) is None
        for bit_index in (-1, 2**64):
            with pytest.raises(OverflowError):
                value.get(bit_index)
        with pytest.raises(TypeError):
            value.get("0")
        await conn.close()

    @pytest.mark.asyncio
    async def test_bit_string_equality(self):
        """Test equality and hash take the bit length into account."""
        conn = await Conn.new(get_test_db_url())
        sql = "SELECT B'101', B'101'::varbit, B'10100000', B'100'"
        text_row = await conn.query_first(sql)
        binary_row = await conn.exec_first(sql)
        assert text_row == binary_row
        bit, varbit, padded, different = binary_row
        assert bit == varbit
        assert hash(bit) == hash(varbit)
        assert bit != padded
        assert bit != different
        assert bit != "101"
        assert len({*text_row, *binary_row}) == 3
        await conn.close()


class TestAsyncXmlAndJsonPath:
    """Test XML and JSONPATH results."""

    @pytest.mark.asyncio
    async def test_xml_and_jsonpath_result(self):
        """Test XML and JSONPATH are decoded as str in both formats."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            result = await getattr(conn, method)(
                "SELECT '<a>\u00e9</a>'::xml, '$.a'::jsonpath, NULL::xml, NULL::jsonpath"
            )
            assert result == ("<a>\u00e9</a>", '$."a"', None, None)
        await conn.close()


class TestAsyncSystemIdentifiers:
    """Test XID, CID, XID8 and OID8 results."""

    @pytest.mark.asyncio
    async def test_system_identifier_result(self):
        """Test transaction and command identifiers at their unsigned bounds."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for cast, maximum in (
                ("xid", 2**32 - 1),
                ("cid", 2**32 - 1),
                ("xid8", 2**64 - 1),
            ):
                for value in (0, 5, maximum):
                    result = await getattr(conn, method)(f"SELECT '{value}'::{cast}")
                    assert result == (value,)
                    assert type(result[0]) is int
                assert await getattr(conn, method)(f"SELECT NULL::{cast}") == (None,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_oid8_result(self):
        """Test OID8 at its unsigned bounds."""
        conn = await Conn.new(get_test_db_url())
        (exists,) = await conn.query_first("SELECT to_regtype('oid8') IS NOT NULL")
        if not exists:
            await conn.close()
            pytest.skip("the server has no oid8 type")
        for method in ("query_first", "exec_first"):
            for value in (0, 5, 2**64 - 1):
                result = await getattr(conn, method)(f"SELECT '{value}'::oid8")
                assert result == (value,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_pg_lsn_result(self):
        """Test PG_LSN is int in binary format and the server's text in text format."""
        conn = await Conn.new(get_test_db_url())
        for text, value in (
            ("0/0", 0),
            ("0/16B3748", 23803720),
            ("1/0", 2**32),
            ("FFFFFFFF/FFFFFFFF", 2**64 - 1),
        ):
            sql = f"SELECT '{text}'::pg_lsn, NULL::pg_lsn"
            (name,) = await conn.query_first(f"SELECT '{text}'::pg_lsn::text")
            result = await conn.exec_first(sql)
            assert result == (value, None)
            assert type(result[0]) is int
            assert await conn.query_first(sql) == (name, None)
        await conn.close()


class TestAsyncVoid:
    """Test VOID results."""

    @pytest.mark.asyncio
    async def test_void_result(self):
        """Test VOID is None for both NULL and non-NULL values."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            result = await getattr(conn, method)(
                "SELECT pg_sleep(0), pg_sleep(NULL), 1"
            )
            assert result == (None, None, 1)
        await conn.close()


class TestAsyncNetworkTypes:
    """Test INET, CIDR, MACADDR and MACADDR8 results."""

    @pytest.mark.asyncio
    async def test_inet_result(self):
        """Test INET is an address, or an interface when it has a prefix."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for text, expected in (
                ("0.0.0.0", IPv4Address("0.0.0.0")),
                ("255.255.255.255", IPv4Address("255.255.255.255")),
                ("10.0.0.1/32", IPv4Address("10.0.0.1")),
                ("10.0.0.1/31", IPv4Interface("10.0.0.1/31")),
                ("10.0.0.1/24", IPv4Interface("10.0.0.1/24")),
                ("10.0.0.1/0", IPv4Interface("10.0.0.1/0")),
                ("::", IPv6Address("::")),
                ("2001:db8::1/128", IPv6Address("2001:db8::1")),
                ("::ffff:1.2.3.4", IPv6Address("::ffff:1.2.3.4")),
                ("2001:db8::1/127", IPv6Interface("2001:db8::1/127")),
                ("2001:db8::1/64", IPv6Interface("2001:db8::1/64")),
                ("ffff::1/0", IPv6Interface("ffff::1/0")),
            ):
                (value,) = await getattr(conn, method)(f"SELECT '{text}'::inet")
                assert value == expected
                assert type(value) is type(expected)
            assert await getattr(conn, method)("SELECT NULL::inet") == (None,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_cidr_result(self):
        """Test CIDR is a network for every prefix length."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for text, expected in (
                ("0.0.0.0/0", IPv4Network("0.0.0.0/0")),
                ("10.0.0.0/8", IPv4Network("10.0.0.0/8")),
                ("10.0.0.1/32", IPv4Network("10.0.0.1/32")),
                ("::/0", IPv6Network("::/0")),
                ("2001:db8::/32", IPv6Network("2001:db8::/32")),
                ("2001:db8::1/128", IPv6Network("2001:db8::1/128")),
            ):
                (value,) = await getattr(conn, method)(f"SELECT '{text}'::cidr")
                assert value == expected
                assert type(value) is type(expected)
            assert await getattr(conn, method)("SELECT NULL::cidr") == (None,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_mac_address_result(self):
        """Test MACADDR and MACADDR8 are lowercase colon-separated str."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for cast, text, expected in (
                ("macaddr", "08-00-2B-01-02-03", "08:00:2b:01:02:03"),
                ("macaddr", "00:00:00:00:00:00", "00:00:00:00:00:00"),
                ("macaddr", "FF:FF:FF:FF:FF:FF", "ff:ff:ff:ff:ff:ff"),
                ("macaddr8", "08:00:2B:01:02:03:04:05", "08:00:2b:01:02:03:04:05"),
                ("macaddr8", "08:00:2b:01:02:03", "08:00:2b:ff:fe:01:02:03"),
            ):
                result = await getattr(conn, method)(f"SELECT '{text}'::{cast}")
                assert result == (expected,)
            result = await getattr(conn, method)("SELECT NULL::macaddr, NULL::macaddr8")
            assert result == (None, None)
        await conn.close()


class TestAsyncArrays:
    """Test array results."""

    @pytest.mark.asyncio
    async def test_array_shape_result(self):
        """Test empty, NULL, nested and custom-bound arrays."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for text, expected in (
                ("{}", []),
                ("{1}", [1]),
                ("{1,2,NULL}", [1, 2, None]),
                ("{NULL}", [None]),
                ("{{1,2},{3,4},{5,NULL}}", [[1, 2], [3, 4], [5, None]]),
                ("{{{1,2,3}},{{4,5,6}}}", [[[1, 2, 3]], [[4, 5, 6]]]),
                ("{{{{{{7}}}}}}", [[[[[[7]]]]]]),
                ("[0:1]={1,2}", [1, 2]),
                ("[-1:0][5:6]={{1,2},{3,4}}", [[1, 2], [3, 4]]),
            ):
                result = await getattr(conn, method)(f"SELECT '{text}'::int4[]")
                assert result == (expected,)
            assert await getattr(conn, method)("SELECT NULL::int4[]") == (None,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_array_element_type_result(self):
        """Test elements are decoded like scalars of the same type."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            for element, values in (
                ("bool", ("true", "false")),
                ("bytea", ("\\x",)),
                ('"char"', ("a", "z")),
                ("name", ("a", "b c")),
                ("int2", ("-32768", "32767")),
                ("int4", ("-2147483648", "2147483647")),
                ("int8", ("-9223372036854775808", "9223372036854775807")),
                ("text", ("", "a,b", "{x}", "NULL", "null", " a ", "\u00e9")),
                ("varchar", ("a", "")),
                ("bpchar", ("a",)),
                ("json", ("[1, 2]", "null")),
                ("jsonb", ("[1, 2]", "null")),
                ("jsonpath", ("$",)),
                ("xml", ("<a/>",)),
                ("float4", ("1.1", "-0.5")),
                ("float8", ("1.1", "1e300")),
                ("numeric", ("1.50", "-100000000000000000000")),
                ("date", ("2026-01-01", "0001-01-01")),
                ("time", ("00:00:00", "23:59:59.999999")),
                ("timestamp", ("2026-01-01 01:02:03",)),
                ("timestamptz", ("2026-01-01 01:02:03+09",)),
                ("uuid", ("00000000-0000-0000-0000-000000000001",)),
                ("inet", ("10.0.0.1", "10.0.0.1/24", "2001:db8::1")),
                ("cidr", ("10.0.0.0/8",)),
                ("macaddr", ("08:00:2b:01:02:03",)),
                ("macaddr8", ("08:00:2b:01:02:03:04:05",)),
                ("varbit", ("", "101")),
                ("bit", ("1", "0")),
                ("int4range", ("[1,5)", "empty")),
                ("int8range", ("[1,5)", "empty")),
                ("daterange", ("[2026-01-01,2026-02-01)", "empty")),
                ("money", ("1", "2")),
            ):
                if element == "bytea" and method == "query_first":
                    continue
                scalars = ", ".join(f"'{value}'::{element}" for value in values)
                (array,) = await getattr(conn, method)(
                    f"SELECT ARRAY[{scalars}, NULL]::{element}[]"
                )
                expected = await getattr(conn, method)(f"SELECT {scalars}, NULL")
                assert array == list(expected), element
                assert [type(value) for value in array] == [
                    type(value) for value in expected
                ]
        await conn.close()

    @pytest.mark.asyncio
    async def test_array_binary_only_result(self):
        """Test element types and values covered only by the binary format."""
        conn = await Conn.new(get_test_db_url())
        for element, values in (
            ("interval", ("1 day 02:03:04",)),
            ("bytea", ("\\x00ff",)),
            ("text", ('a"b', "a\\b", "a\nb")),
            ("jsonb", ('{"a": 1}',)),
            ("tsrange", ("[2026-01-01,2026-02-01)", "empty")),
            ("tstzrange", ("[2026-01-01,2026-02-01)", "empty")),
        ):
            scalars = ", ".join(f"'{value}'::{element}" for value in values)
            (array,) = await conn.exec_first(f"SELECT ARRAY[{scalars}, NULL]")
            expected = await conn.exec_first(f"SELECT {scalars}, NULL")
            assert array == list(expected), element
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_array_large_result(self):
        """Test a large array, and arrays as dict values."""
        conn = await Conn.new(get_test_db_url())
        sql = "SELECT array_agg(g ORDER BY g) AS a FROM generate_series(1, 100000) g"
        for method in ("query", "exec"):
            rows = await getattr(conn, method)(sql, as_dict=True)
            assert rows == [{"a": list(range(1, 100001))}]
        await conn.close()

    @pytest.mark.asyncio
    async def test_array_element_error_connection_usable(self):
        """Test an element that cannot be decoded raises and keeps the connection usable."""
        conn = await Conn.new(get_test_db_url())
        for method in ("query_first", "exec_first"):
            with pytest.raises(PythonObjectCreationError):
                await getattr(conn, method)("SELECT ARRAY['[1,)'::int4range]")
            assert await getattr(conn, method)("SELECT ARRAY[1]") == ([1],)
        await conn.close()


class TestAsyncObjectIdentifierAliases:
    """Test REG* results."""

    @pytest.mark.asyncio
    async def test_reg_type_result(self):
        """Test REG* types are int in binary format and the name in text format."""
        conn = await Conn.new(get_test_db_url())
        assert await conn.exec_first("SELECT 'pg_class'::regclass") == (1259,)
        assert await conn.query_first("SELECT 'pg_class'::regclass") == ("pg_class",)
        assert await conn.exec_first("SELECT 4294967295::oid::regclass") == (2**32 - 1,)
        assert await conn.query_first("SELECT 4294967295::oid::regclass") == (
            "4294967295",
        )
        for value, cast in (
            ("'int4pl'", "regproc"),
            ("'int4pl(int4,int4)'", "regprocedure"),
            ("'|/'", "regoper"),
            ("'+(int4,int4)'", "regoperator"),
            ("'pg_class'", "regclass"),
            ("'int4'", "regtype"),
            ("quote_ident(current_user)", "regrole"),
            ("'pg_catalog'", "regnamespace"),
            ("'english'", "regconfig"),
            ("'simple'", "regdictionary"),
            ("'\"C\"'", "regcollation"),
        ):
            sql = f"SELECT {value}::{cast}, NULL::{cast}"
            oid, name = await conn.query_first(
                f"SELECT {value}::{cast}::oid, {value}::{cast}::text"
            )
            result = await conn.exec_first(sql)
            assert result == (oid, None)
            assert type(result[0]) is int
            assert await conn.query_first(sql) == (name, None)
        await conn.close()

    @pytest.mark.asyncio
    async def test_regdatabase_result(self):
        """Test REGDATABASE on servers that have it."""
        conn = await Conn.new(get_test_db_url())
        (exists,) = await conn.query_first(
            "SELECT to_regtype('regdatabase') IS NOT NULL"
        )
        if not exists:
            await conn.close()
            pytest.skip("the server has no regdatabase type")
        sql = "SELECT quote_ident(current_database())::regdatabase, NULL::regdatabase"
        oid, name = await conn.query_first(
            "SELECT oid, quote_ident(datname) FROM pg_database"
            " WHERE datname = current_database()"
        )
        assert await conn.exec_first(sql) == (oid, None)
        assert await conn.query_first(sql) == (name, None)
        await conn.close()
