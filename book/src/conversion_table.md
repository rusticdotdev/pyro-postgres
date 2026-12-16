# Conversion Table

- Empty parameter cell: not implemented. The value is rejected with an error.
- Empty result cell: not implemented. The raw value is returned: `bytes` from `exec`, `str` from `query`.
- SQL `NULL` is `None` in both directions.

## Number

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
| `bool` | `bool` (`BOOLEAN`) | `bool` |
| `int` | `int2` (`SMALLINT`) | `int` |
| `int` | `int4` (`INTEGER`) | `int` |
| `int` | `int8` (`BIGINT`) | `int` |
| `float`, `int` | `float4` (`REAL`) | `float` |
| `float`, `int` | `float8` (`DOUBLE PRECISION`) | `float` |
| `decimal.Decimal`,<br>`float`, `str` | `numeric` (`DECIMAL`) | `decimal.Decimal` |
| `int` (minor units) | `money`<br>⚠️ [Avoid `money`; prefer `numeric`](https://wiki.postgresql.org/wiki/Don%27t_Do_This#Don.27t_use_money) |  |

## String

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
| `str`,<br>`dict`, `list`, `tuple` (as JSON) | `text` | `str` |
| `str`,<br>`dict`, `list`, `tuple` (as JSON) | `varchar` (`CHARACTER VARYING`) | `str` |
| `str`,<br>`dict`, `list`, `tuple` (as JSON) | `bpchar` (`CHARACTER`)<br>⚠️ [Avoid `char(n)`; prefer `text`](https://wiki.postgresql.org/wiki/Don%27t_Do_This#Don.27t_use_char.28n.29) | `str` |
| `str`,<br>`dict`, `list`, `tuple` (as JSON) | `name` | `str` |
|  | `char` | `str` |
| `bytes`, `bytearray` | `bytea` | `bytes` |
|  | `bit` | `BitString` |
|  | `varbit` (`BIT VARYING`) | `BitString` |

## Date, Time

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
| `datetime.date` | `date` | `datetime.date` |
| `datetime.time` | `time` (`TIME WITHOUT TIME ZONE`) | `datetime.time` |
|  | `timetz` (`TIME WITH TIME ZONE`)<br>⚠️ [Avoid `timetz`; prefer `timestamptz`](https://wiki.postgresql.org/wiki/Don%27t_Do_This#Don.27t_use_timetz) | error |
| `datetime.datetime` (naive) | `timestamp` (`TIMESTAMP WITHOUT TIME ZONE`)<br>⚠️ [Avoid `timestamp`; prefer `timestamptz`](https://wiki.postgresql.org/wiki/Don%27t_Do_This#Don.27t_use_timestamp_.28without_time_zone.29) | `datetime.datetime` (naive) |
| `datetime.datetime` (aware) | `timestamptz` (`TIMESTAMP WITH TIME ZONE`) | `datetime.datetime` (aware, UTC) |
| `datetime.timedelta` | `interval` | `datetime.timedelta`<br>(error from `query`, or with months) |

## UUID, JSON, XML

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
| `uuid.UUID` | `uuid` | `uuid.UUID` |
| `dict`, `list`, `tuple`,<br>`str`,<br>`Json`, `Jsonb` | `json` | `str` |
| `dict`, `list`, `tuple`,<br>`str`,<br>`Json`, `Jsonb` | `jsonb` | `str` |
| `str` | `jsonpath` | `str` |
| `str` | `xml` | `str` |

## Network

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
|  | `inet` | `ipaddress.IPv4Address`, `IPv6Address`,<br>`IPv4Interface`, `IPv6Interface` (with a prefix) |
|  | `cidr` | `ipaddress.IPv4Network`, `IPv6Network` |
|  | `macaddr` | `str` |
|  | `macaddr8` | `str` |

## Geometric

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
|  | `point` |  |
|  | `line` |  |
|  | `lseg` |  |
|  | `box` |  |
|  | `path` |  |
|  | `polygon` |  |
|  | `circle` |  |

## Text Search

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
|  | `tsvector` |  |
|  | `tsquery` |  |
|  | `gtsvector` |  |

## Range, Multirange

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
| `range` | `int4range` | `range` (error if unbounded) |
| `range` | `int8range` | `range` (error if unbounded) |
|  | `numrange` |  |
|  | `tsrange` |  |
|  | `tstzrange` |  |
|  | `daterange` |  |
|  | `int4multirange` |  |
|  | `int8multirange` |  |
|  | `nummultirange` |  |
|  | `tsmultirange` |  |
|  | `tstzmultirange` |  |
|  | `datemultirange` |  |

## Array

Elements are converted like the element type.
`query` raises an error if the text form of the array contains a backslash:
`json[]` and `jsonb[]` with objects or strings, `text[]` with `"` or `\`, `bytea[]`, `tsrange[]`, `tstzrange[]`,
`jsonpath[]` with keys, and `xml[]` with attributes. Use `exec` for these.

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
|  | `_xml` | `list` |
|  | `_json` | `list` |
|  | `_pg_type` |  |
|  | `_pg_attribute` |  |
|  | `_xid8` |  |
|  | `_pg_proc` |  |
|  | `_pg_class` |  |
|  | `_line` |  |
|  | `_cidr` | `list` |
|  | `_circle` |  |
|  | `_macaddr8` | `list` |
|  | `_money` | `list` of raw values |
|  | `_bool` | `list` |
|  | `_bytea` | `list` |
|  | `_char` | `list` |
|  | `_name` | `list` |
|  | `_int2` | `list` |
|  | `_int2vector` |  |
|  | `_int4` | `list` |
|  | `_regproc` |  |
|  | `_text` | `list` |
|  | `_tid` |  |
|  | `_xid` |  |
|  | `_cid` |  |
|  | `_oidvector` |  |
|  | `_bpchar` | `list` |
|  | `_varchar` | `list` |
|  | `_int8` | `list` |
|  | `_point` |  |
|  | `_lseg` |  |
|  | `_path` |  |
|  | `_box` |  |
|  | `_float4` | `list` |
|  | `_float8` | `list` |
|  | `_polygon` |  |
|  | `_oid` |  |
|  | `_aclitem` |  |
|  | `_macaddr` | `list` |
|  | `_inet` | `list` |
|  | `_timestamp` | `list` |
|  | `_date` | `list` |
|  | `_time` | `list` |
|  | `_timestamptz` | `list` |
|  | `_interval` | `list` (error from `query`) |
|  | `_numeric` | `list` |
|  | `_cstring` |  |
|  | `_timetz` |  |
|  | `_bit` | `list` |
|  | `_varbit` | `list` |
|  | `_refcursor` |  |
|  | `_regprocedure` |  |
|  | `_regoper` |  |
|  | `_regoperator` |  |
|  | `_regclass` |  |
|  | `_regtype` |  |
|  | `_record` |  |
|  | `_txid_snapshot` |  |
|  | `_uuid` | `list` |
|  | `_pg_lsn` |  |
|  | `_tsvector` |  |
|  | `_gtsvector` |  |
|  | `_tsquery` |  |
|  | `_regconfig` |  |
|  | `_regdictionary` |  |
|  | `_jsonb` | `list` |
|  | `_int4range` | `list` |
|  | `_numrange` |  |
|  | `_tsrange` | `list` of raw values |
|  | `_tstzrange` | `list` of raw values |
|  | `_daterange` | `list` of raw values |
|  | `_int8range` | `list` |
|  | `_jsonpath` | `list` |
|  | `_regnamespace` |  |
|  | `_regrole` |  |
|  | `_regcollation` |  |
|  | `_pg_snapshot` |  |
|  | `_int4multirange` |  |
|  | `_nummultirange` |  |
|  | `_tsmultirange` |  |
|  | `_tstzmultirange` |  |
|  | `_datemultirange` |  |
|  | `_int8multirange` |  |
|  | `_oid8` |  |
|  | `_regdatabase` |  |

## System

| Python (Query Parameter) | PostgreSQL | Python (Query Result) |
|---|---|---|
|  | `oid` | `int` |
|  | `oid8` | `int` |
|  | `regproc` | `int` (`str` from `query`) |
|  | `regprocedure` | `int` (`str` from `query`) |
|  | `regoper` | `int` (`str` from `query`) |
|  | `regoperator` | `int` (`str` from `query`) |
|  | `regclass` | `int` (`str` from `query`) |
|  | `regtype` | `int` (`str` from `query`) |
|  | `regrole` | `int` (`str` from `query`) |
|  | `regnamespace` | `int` (`str` from `query`) |
|  | `regconfig` | `int` (`str` from `query`) |
|  | `regdictionary` | `int` (`str` from `query`) |
|  | `regcollation` | `int` (`str` from `query`) |
|  | `regdatabase` | `int` (`str` from `query`) |
|  | `xid` | `int` |
|  | `xid8` | `int` |
|  | `cid` | `int` |
|  | `tid` |  |
|  | `pg_lsn` | `int` (`str` from `query`) |
|  | `txid_snapshot` |  |
|  | `pg_snapshot` |  |
|  | `int2vector` |  |
|  | `oidvector` |  |
|  | `aclitem` |  |
|  | `refcursor` |  |
|  | `pg_node_tree` |  |
|  | `pg_ndistinct` |  |
|  | `pg_dependencies` |  |
|  | `pg_mcv_list` |  |
|  | `pg_brin_bloom_summary` |  |
|  | `pg_brin_minmax_multi_summary` |  |
|  | `pg_type` |  |
|  | `pg_attribute` |  |
|  | `pg_proc` |  |
|  | `pg_class` |  |
|  | `pg_database` |  |
|  | `pg_parameter_acl` |  |
|  | `pg_authid` |  |
|  | `pg_auth_members` |  |
|  | `pg_shseclabel` |  |
|  | `pg_subscription` |  |
|  | `pg_ddl_command` |  |
|  | `table_am_handler` |  |
|  | `index_am_handler` |  |
|  | `unknown` |  |
|  | `record` |  |
|  | `cstring` |  |
|  | `any` |  |
|  | `anyarray` |  |
|  | `void` | `None` |
|  | `trigger` |  |
|  | `language_handler` |  |
|  | `internal` |  |
|  | `anyelement` |  |
|  | `anynonarray` |  |
|  | `fdw_handler` |  |
|  | `tsm_handler` |  |
|  | `anyenum` |  |
|  | `anyrange` |  |
|  | `event_trigger` |  |
|  | `anymultirange` |  |
|  | `anycompatiblemultirange` |  |
|  | `anycompatible` |  |
|  | `anycompatiblearray` |  |
|  | `anycompatiblenonarray` |  |
|  | `anycompatiblerange` |  |
