"""Tests for async transactions."""

import pytest

from pyro_postgres import IsolationLevel
from pyro_postgres.async_ import Conn
from pyro_postgres.error import (
    IncorrectApiUsageError,
    PostgresError,
    TransactionClosedError,
    TransactionFailed,
)

from ..conftest import (
    cleanup_test_table_async,
    get_test_db_url,
    setup_test_table_async,
)


class TestAsyncTransactionContextManager:
    """Test async transaction context manager."""

    @pytest.mark.asyncio
    async def test_transaction_commit_on_success(self):
        """Test transaction commits on successful exit."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx() as txn:
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        # Data should be committed
        result = await conn.query_first("SELECT name FROM test_table")
        assert result
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_transaction_rollback_on_exception(self):
        """Test transaction rolls back on exception."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        try:
            async with conn.tx() as txn:
                await conn.query_drop(
                    "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
                )
                raise ValueError("Simulated error")
        except ValueError:
            pass

        # Data should be rolled back
        result = await conn.query_first("SELECT name FROM test_table")
        assert result is None

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_transaction_multiple_operations(self):
        """Test transaction with multiple operations."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx() as txn:
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Bob', 25)"
            )
            await conn.query_drop(
                "UPDATE test_table SET age = age + 1 WHERE name = 'Alice'"
            )

        results = await conn.query("SELECT name, age FROM test_table ORDER BY name")
        assert len(results) == 2
        assert results[0] == ("Alice", 31)
        assert results[1] == ("Bob", 25)

        await cleanup_test_table_async(conn)
        await conn.close()


class TestAsyncTransactionExplicit:
    """Test async transaction with explicit commit/rollback."""

    @pytest.mark.asyncio
    async def test_explicit_commit(self):
        """Test explicit commit."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx() as tx:
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )
            await tx.commit()

        result = await conn.query_first("SELECT name FROM test_table")
        assert result
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_explicit_rollback(self):
        """Test explicit rollback."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx() as tx:
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )
            await tx.rollback()

        result = await conn.query_first("SELECT name FROM test_table")
        assert result is None

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_commit_without_context_raises(self):
        """Test commit without starting transaction raises error."""
        conn = await Conn.new(get_test_db_url())

        txn = conn.tx()
        with pytest.raises(IncorrectApiUsageError):
            await txn.commit()

        await conn.close()

    @pytest.mark.asyncio
    async def test_rollback_without_context_raises(self):
        """Test rollback without starting transaction raises error."""
        conn = await Conn.new(get_test_db_url())

        txn = conn.tx()
        with pytest.raises(IncorrectApiUsageError):
            await txn.rollback()

        await conn.close()

    @pytest.mark.asyncio
    async def test_commit_after_commit_raises(self):
        """Test commit after commit raises error."""
        conn = await Conn.new(get_test_db_url())

        async with conn.tx() as tx:
            await tx.commit()
            with pytest.raises(TransactionClosedError):
                await tx.commit()

        await conn.close()

    @pytest.mark.asyncio
    async def test_rollback_after_rollback_raises(self):
        """Test rollback after rollback raises error."""
        conn = await Conn.new(get_test_db_url())

        async with conn.tx() as tx:
            await tx.rollback()
            with pytest.raises(TransactionClosedError):
                await tx.rollback()

        await conn.close()


class TestAsyncTransactionIsolationLevel:
    """Test async transaction isolation levels."""

    @pytest.mark.asyncio
    async def test_read_uncommitted(self):
        """Test READ UNCOMMITTED isolation level."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx(isolation_level=IsolationLevel.ReadUncommitted):
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        result = await conn.query_first("SELECT name FROM test_table")
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_read_committed(self):
        """Test READ COMMITTED isolation level."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx(isolation_level=IsolationLevel.ReadCommitted):
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        result = await conn.query_first("SELECT name FROM test_table")
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_repeatable_read(self):
        """Test REPEATABLE READ isolation level."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx(isolation_level=IsolationLevel.RepeatableRead):
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        result = await conn.query_first("SELECT name FROM test_table")
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_serializable(self):
        """Test SERIALIZABLE isolation level."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx(isolation_level=IsolationLevel.Serializable):
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        result = await conn.query_first("SELECT name FROM test_table")
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()


class TestAsyncTransactionReadOnly:
    """Test async transaction readonly mode."""

    @pytest.mark.asyncio
    async def test_readonly_true(self):
        """Test transaction with readonly=True."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        # Insert data first
        await conn.query_drop("INSERT INTO test_table (name, age) VALUES ('Alice', 30)")

        async with conn.tx(readonly=True):
            # Reading should work
            result = await conn.query_first("SELECT name FROM test_table")
            assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_readonly_false(self):
        """Test transaction with readonly=False (read-write)."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        async with conn.tx(readonly=False):
            await conn.query_drop(
                "INSERT INTO test_table (name, age) VALUES ('Alice', 30)"
            )

        result = await conn.query_first("SELECT name FROM test_table")
        assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_readonly_with_isolation_level(self):
        """Test transaction with both readonly and isolation level."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)

        await conn.query_drop("INSERT INTO test_table (name, age) VALUES ('Alice', 30)")

        async with conn.tx(isolation_level=IsolationLevel.Serializable, readonly=True):
            result = await conn.query_first("SELECT name FROM test_table")
            assert result[0] == "Alice"

        await cleanup_test_table_async(conn)
        await conn.close()


async def setup_deferred_fk_tables_async(conn):
    await conn.query_drop("CREATE TEMP TABLE tx_parent (id INT PRIMARY KEY)")
    await conn.query_drop(
        "CREATE TEMP TABLE tx_child ("
        "id INT PRIMARY KEY, "
        "parent_id INT REFERENCES tx_parent(id) DEFERRABLE INITIALLY DEFERRED)"
    )


class TestAsyncTransactionFailed:
    """Test async TransactionFailed on commit."""

    @pytest.mark.asyncio
    async def test_successful_block_commits(self):
        """Test a successful block commits without raising."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
            await conn.query_drop("INSERT INTO tx_child (id, parent_id) VALUES (1, 1)")

        assert await conn.query("SELECT id, parent_id FROM tx_child") == [(1, 1)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_deferred_fk_violation_on_exit_raises(self):
        """Test a deferred FK violation at COMMIT raises TransactionFailed."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        with pytest.raises(TransactionFailed, match="violates foreign key constraint"):
            async with conn.tx():
                await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
                await conn.query_drop(
                    "INSERT INTO tx_child (id, parent_id) VALUES (1, 999)"
                )

        assert await conn.query("SELECT id FROM tx_parent") == []
        assert await conn.query("SELECT id FROM tx_child") == []

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (2)")
        assert await conn.query("SELECT id FROM tx_parent") == [(2,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_deferred_fk_violation_on_explicit_commit_raises(self):
        """Test a deferred FK violation at explicit commit raises TransactionFailed."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        async with conn.tx() as tx:
            await conn.query_drop(
                "INSERT INTO tx_child (id, parent_id) VALUES (1, 999)"
            )
            with pytest.raises(
                TransactionFailed, match="violates foreign key constraint"
            ):
                await tx.commit()

        assert await conn.query("SELECT id FROM tx_child") == []
        assert await conn.query_first("SELECT 1") == (1,)

        async with conn.tx() as tx:
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (3)")
            await tx.commit()
        assert await conn.query("SELECT id FROM tx_parent") == [(3,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_swallowed_error_on_exit_rolls_back_silently(self):
        """Test an aborted transaction is rolled back at exit without raising."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
            try:
                await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
            except PostgresError:
                pass

        assert await conn.query("SELECT id FROM tx_parent") == []

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
        assert await conn.query("SELECT id FROM tx_parent") == [(1,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_swallowed_error_on_explicit_commit_rolls_back_silently(self):
        """Test an aborted transaction is rolled back on explicit commit without raising."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        async with conn.tx() as tx:
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
            try:
                await conn.query_drop("SELECT 1/0")
            except PostgresError:
                pass
            await tx.commit()

        assert await conn.query("SELECT id FROM tx_parent") == []

        await conn.query_drop("INSERT INTO tx_parent (id) VALUES (5)")
        assert await conn.query("SELECT id FROM tx_parent") == [(5,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_user_exception_propagates_unchanged(self):
        """Test a user exception propagates unchanged and the block is rolled back."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        original = KeyError("missing")
        with pytest.raises(KeyError) as exc_info:
            async with conn.tx():
                await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
                raise original
        assert exc_info.value is original

        assert await conn.query("SELECT id FROM tx_parent") == []

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
        assert await conn.query("SELECT id FROM tx_parent") == [(1,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_user_exception_after_swallowed_error_propagates_unchanged(self):
        """Test a user exception in an aborted transaction propagates unchanged."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        with pytest.raises(KeyError):
            async with conn.tx():
                await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
                try:
                    await conn.query_drop("SELECT 1/0")
                except PostgresError:
                    pass
                raise KeyError("missing")

        assert await conn.query("SELECT id FROM tx_parent") == []
        assert await conn.query_first("SELECT 1") == (1,)
        await conn.close()

    @pytest.mark.asyncio
    async def test_consecutive_failed_transactions(self):
        """Test multiple consecutive failed transactions keep the connection usable."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        for i in range(3):
            with pytest.raises(TransactionFailed):
                async with conn.tx():
                    await conn.exec_drop(
                        "INSERT INTO tx_child (id, parent_id) VALUES ($1, 999)", (i,)
                    )
            async with conn.tx():
                try:
                    await conn.query_drop("SELECT 1/0")
                except PostgresError:
                    pass

        assert await conn.query("SELECT id FROM tx_child") == []
        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
            await conn.query_drop("INSERT INTO tx_child (id, parent_id) VALUES (1, 1)")
        assert await conn.query("SELECT id, parent_id FROM tx_child") == [(1, 1)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_nested_transaction_raises(self):
        """Test a nested transaction raises and the outer one is rolled back."""
        conn = await Conn.new(get_test_db_url())
        await setup_deferred_fk_tables_async(conn)

        with pytest.raises(IncorrectApiUsageError, match="nested transactions"):
            async with conn.tx():
                await conn.query_drop("INSERT INTO tx_parent (id) VALUES (1)")
                async with conn.tx():
                    await conn.query_drop("INSERT INTO tx_parent (id) VALUES (2)")

        assert await conn.query("SELECT id FROM tx_parent") == []

        async with conn.tx():
            await conn.query_drop("INSERT INTO tx_parent (id) VALUES (3)")
        assert await conn.query("SELECT id FROM tx_parent") == [(3,)]
        await conn.close()

    def test_transaction_failed_is_exception_subclass(self):
        """Test TransactionFailed is a plain Exception subclass."""
        assert issubclass(TransactionFailed, Exception)
        assert not issubclass(TransactionFailed, PostgresError)
