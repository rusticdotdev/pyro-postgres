"""Tests for sync pipeline mode (batching multiple queries)."""

import pytest
from pyro_postgres.sync import Conn

from ..conftest import (
    cleanup_test_table_sync,
    get_test_db_url,
    setup_test_table_sync,
)


class TestSyncPipelineBasic:
    """Test basic sync pipeline functionality."""

    def test_pipeline_basic_usage(self):
        """Test basic pipeline with exec and read_collect."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))
            p.sync()
            result1 = p.read_collect()
            result2 = p.read_collect()
        assert len(result1) == 1
        assert result1[0][0] == 1
        assert len(result2) == 1
        assert result2[0][0] == 2
        conn.close()

    def test_pipeline_read_first(self):
        """Test pipeline with read_first."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT $1::int", (42,))
            p.sync()
            result = p.read_first()
        assert result is not None
        assert result[0] == 42
        conn.close()

    def test_pipeline_read_first_no_results(self):
        """Test pipeline read_first with no results returns None."""
        conn = Conn(get_test_db_url())
        setup_test_table_sync(conn)
        with conn.pipeline() as p:
            p.exec("SELECT name FROM test_table WHERE age > $1", (1000,))
            p.sync()
            result = p.read_first()
        assert result is None
        cleanup_test_table_sync(conn)
        conn.close()

    def test_pipeline_read_drop(self):
        """Test pipeline with read_drop."""
        conn = Conn(get_test_db_url())
        setup_test_table_sync(conn)
        with conn.pipeline() as p:
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Alice", 30),
            )
            p.sync()
            p.read_drop()
        # Verify the insert happened
        result = conn.query_first("SELECT name FROM test_table WHERE name = 'Alice'")
        assert result is not None
        assert result[0] == "Alice"
        cleanup_test_table_sync(conn)
        conn.close()


class TestSyncPipelineMultiple:
    """Test pipeline with multiple operations."""

    def test_pipeline_multiple_queries(self):
        """Test pipeline with multiple queries."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            p.exec("SELECT 3::int", ())
            p.exec("SELECT 4::int", ())
            p.sync()
            r1 = p.read_first()
            r2 = p.read_first()
            r3 = p.read_first()
            r4 = p.read_first()
        assert r1[0] == 1
        assert r2[0] == 2
        assert r3[0] == 3
        assert r4[0] == 4
        conn.close()

    def test_pipeline_insert_and_select(self):
        """Test pipeline with INSERT and SELECT operations."""
        conn = Conn(get_test_db_url())
        setup_test_table_sync(conn)
        with conn.pipeline() as p:
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Alice", 30),
            )
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Bob", 25),
            )
            p.exec("SELECT COUNT(*) FROM test_table", ())
            p.sync()
            p.read_drop()
            p.read_drop()
            count = p.read_first()
        assert count[0] == 2
        cleanup_test_table_sync(conn)
        conn.close()


class TestSyncPipelineAsDict:
    """Test pipeline with as_dict parameter."""

    def test_read_first_as_dict(self):
        """Test read_first with as_dict=True returns dictionary."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 42 as answer, 'hello' as greeting", ())
            p.sync()
            result = p.read_first(as_dict=True)
        assert result is not None
        assert isinstance(result, dict)
        assert result["answer"] == 42
        assert result["greeting"] == "hello"
        conn.close()

    def test_read_collect_as_dict(self):
        """Test read_collect with as_dict=True returns list of dictionaries."""
        conn = Conn(get_test_db_url())
        setup_test_table_sync(conn)
        conn.exec_drop(
            "INSERT INTO test_table (name, age) VALUES ($1, $2)",
            ("Alice", 30),
        )
        conn.exec_drop(
            "INSERT INTO test_table (name, age) VALUES ($1, $2)",
            ("Bob", 25),
        )
        with conn.pipeline() as p:
            p.exec("SELECT name, age FROM test_table ORDER BY age", ())
            p.sync()
            results = p.read_collect(as_dict=True)
        assert len(results) == 2
        assert all(isinstance(r, dict) for r in results)
        assert results[0]["name"] == "Bob"
        assert results[0]["age"] == 25
        assert results[1]["name"] == "Alice"
        assert results[1]["age"] == 30
        cleanup_test_table_sync(conn)
        conn.close()


class TestSyncPipelineCleanup:
    """Test pipeline cleanup behavior."""

    def test_cleanup_on_exit(self):
        """Test that unread operations are cleaned up on exit."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            p.sync()
            # Only read the first, leave the second unread
            p.read_first()
            # __exit__ should drain the second
        # Connection should still be usable after cleanup
        result = conn.query_first("SELECT 42 as answer")
        assert result[0] == 42
        conn.close()

    def test_cleanup_without_sync(self):
        """Test that cleanup handles pending operations without sync."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            # No sync(), no read - cleanup should handle this
        # Connection should still be usable after cleanup
        result = conn.query_first("SELECT 42 as answer")
        assert result[0] == 42
        conn.close()


class TestSyncPipelineState:
    """Test pipeline state methods."""

    def test_pending_count(self):
        """Test pending_count method."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            assert p.pending_count() == 0
            p.exec("SELECT 1::int", ())
            assert p.pending_count() == 1
            p.exec("SELECT 2::int", ())
            assert p.pending_count() == 2
            p.sync()
            p.read_first()
            assert p.pending_count() == 1
            p.read_first()
            assert p.pending_count() == 0
        conn.close()

    def test_is_aborted_false(self):
        """Test is_aborted returns False for successful operations."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            assert p.is_aborted() is False
            p.exec("SELECT 1::int", ())
            p.sync()
            assert p.is_aborted() is False
            p.read_first()
            assert p.is_aborted() is False
        conn.close()


class TestSyncPipelineErrors:
    """Test pipeline error handling."""

    def test_error_outside_context(self):
        """Test that operations fail outside context manager."""
        conn = Conn(get_test_db_url())
        p = conn.pipeline()
        with pytest.raises(Exception):
            p.exec("SELECT 1::int", ())
        conn.close()

    def test_double_enter(self):
        """Test that entering twice raises error."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            with pytest.raises(Exception):
                p.__enter__()
        conn.close()

    def test_sql_error(self):
        """Test SQL error propagation in pipeline."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1/0", ())
            p.sync()
            # Reading should fail with division by zero
            with pytest.raises(Exception) as exc_info:
                p.read_first()
            assert "division by zero" in str(exc_info.value).lower()
        conn.close()

    def test_aborted_state(self):
        """Test pipeline abort state after error."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 1/0", ())  # This will fail
            p.exec("SELECT 2::int", ())
            p.sync()

            # First operation succeeds
            r1 = p.read_first()
            assert r1[0] == 1
            assert p.is_aborted() is False

            # Second fails - pipeline becomes aborted
            with pytest.raises(Exception):
                p.read_first()
            assert p.is_aborted() is True

            # Subsequent reads should also fail due to aborted state
            with pytest.raises(Exception) as exc_info:
                p.read_first()
            assert "aborted" in str(exc_info.value).lower()
        conn.close()


class TestSyncPipelineAdvanced:
    """Advanced pipeline tests - multiple rows, prepared statements, etc."""

    def test_multiple_rows(self):
        """Test query with multiple rows."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT * FROM (VALUES (1), (2), (3)) AS t(n)", ())
            p.sync()
            results = p.read_collect()
        assert len(results) == 3
        assert results[0][0] == 1
        assert results[1][0] == 2
        assert results[2][0] == 3
        conn.close()

    def test_no_rows(self):
        """Test query returning no rows."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1 WHERE false", ())
            p.sync()
            results = p.read_collect()
        assert len(results) == 0
        conn.close()

    def test_with_prepared_statement(self):
        """Test using prepared statements in pipeline."""
        conn = Conn(get_test_db_url())
        # Prepare statement outside pipeline
        stmt = conn.prepare("SELECT $1::int * 2")
        with conn.pipeline() as p:
            p.exec(stmt, (5,))
            p.exec(stmt, (10,))
            p.sync()
            r1 = p.read_first()
            r2 = p.read_first()
        assert r1[0] == 10
        assert r2[0] == 20
        conn.close()

    def test_insert_returning(self):
        """Test INSERT with RETURNING in pipeline."""
        conn = Conn(get_test_db_url())
        setup_test_table_sync(conn)
        with conn.pipeline() as p:
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2) RETURNING id",
                ("Alice", 30),
            )
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2) RETURNING id",
                ("Bob", 25),
            )
            p.sync()
            r1 = p.read_first()
            r2 = p.read_first()
        assert r1 is not None
        assert r2 is not None
        # IDs should be sequential
        assert r1[0] < r2[0]
        cleanup_test_table_sync(conn)
        conn.close()

    def test_empty_pipeline(self):
        """Test empty pipeline (just sync)."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.sync()
        # Should complete without error
        # Connection should still be usable
        result = conn.query_first("SELECT 42 as answer")
        assert result[0] == 42
        conn.close()


class TestSyncPipelineReadWithoutSync:
    """Test reading results without sync()."""

    def test_read_without_sync(self):
        """Test results can be read without sync()."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))
            r1 = p.read_first()
            r2 = p.read_first()
        assert r1[0] == 1
        assert r2[0] == 2
        conn.close()

    def test_interleaved_exec_read(self):
        """Test interleaved exec/read pattern without sync()."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            # First batch of execs
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))

            # Read first two
            r1 = p.read_first()
            r2 = p.read_first()

            # Second batch of execs
            p.exec("SELECT $1::int", (3,))
            p.exec("SELECT $1::int", (4,))

            # Read remaining
            r3 = p.read_first()
            r4 = p.read_first()

        assert r1[0] == 1
        assert r2[0] == 2
        assert r3[0] == 3
        assert r4[0] == 4
        conn.close()

    def test_partial_read_then_exec(self):
        """Test partial reads then more execs before reading rest."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            # Queue 3 operations
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))
            p.exec("SELECT $1::int", (3,))

            # Read only first one
            r1 = p.read_first()

            # Queue more operations before reading the rest
            p.exec("SELECT $1::int", (4,))
            p.exec("SELECT $1::int", (5,))

            r2 = p.read_first()

            r3 = p.read_first()

            # Read remaining
            r4 = p.read_first()
            r5 = p.read_first()

        assert r1[0] == 1
        assert r2[0] == 2
        assert r3[0] == 3
        assert r4[0] == 4
        assert r5[0] == 5
        conn.close()

    def test_complex_interleave(self):
        """Test complex interleaving: exec, read, exec, read, exec, read."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            results = []
            for i in range(1, 6):
                p.exec("SELECT $1::int", (i,))
                r = p.read_first()
                results.append(r[0])
        assert results == [1, 2, 3, 4, 5]
        conn.close()


class TestSyncPipelineErrorRecovery:
    """Test pipeline error recovery behavior."""

    def test_multiple_batches_with_error(self):
        """Test multiple exec/read batches with error in between."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            # First batch - all succeed
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))
            p.sync()

            r1 = p.read_first()
            r2 = p.read_first()

            assert r1[0] == 1
            assert r2[0] == 2

            # Second batch - has an error
            p.exec("SELECT $1::int", (3,))
            p.exec("SELECT 1/0", ())  # Error
            p.exec("SELECT $1::int", (5,))
            p.sync()

            r3 = p.read_first()
            assert r3[0] == 3

            # Second fails
            with pytest.raises(Exception):
                p.read_first()

            # Third should fail due to aborted state
            with pytest.raises(Exception) as exc_info:
                p.read_first()
            assert "aborted" in str(exc_info.value).lower()

        # Pipeline should recover after error via cleanup
        # Connection should still be usable
        check = conn.query_first("SELECT 42")
        assert check[0] == 42
        conn.close()

    def test_error_recovery_new_batch(self):
        """Test recovery after error - can start new pipeline."""
        conn = Conn(get_test_db_url())

        # First pipeline with error
        with conn.pipeline() as p:
            p.exec("SELECT 1/0", ())
            p.sync()
            with pytest.raises(Exception):
                p.read_first()

        # Second pipeline should work fine
        with conn.pipeline() as p:
            p.exec("SELECT $1::int", (100,))
            p.sync()
            r1 = p.read_first()
        assert r1[0] == 100
        conn.close()

    def test_continue_after_error_batch(self):
        """Test pipeline continues after error batch with new batch."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            # First batch - has an error in the middle
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT 1/0", ())  # Error
            p.exec("SELECT $1::int", (3,))
            p.sync()

            # Read first batch
            r1 = p.read_first()
            assert r1[0] == 1

            # Second fails
            with pytest.raises(Exception):
                p.read_first()

            # Third fails due to aborted
            with pytest.raises(Exception):
                p.read_first()

            # After reading everything up to the sync,
            # pipeline should recover and allow new batch
            p.exec("SELECT $1::int", (4,))
            p.exec("SELECT $1::int", (5,))

            r4 = p.read_first()
            r5 = p.read_first()

        assert r4[0] == 4
        assert r5[0] == 5
        conn.close()

    def test_error_without_sync_aborts_until_sync(self):
        """Test the pipeline stays aborted after an error until sync()."""
        conn = Conn(get_test_db_url())
        with conn.pipeline() as p:
            p.exec("SELECT 1/0")
            with pytest.raises(Exception, match="division by zero"):
                p.read_first()
            p.exec("SELECT 1")
            with pytest.raises(Exception, match="aborted"):
                p.read_first()
            p.sync()
            p.exec("SELECT 2")
            assert p.read_first() == (2,)
        assert conn.query("SELECT 3") == [(3,)]
        conn.close()
