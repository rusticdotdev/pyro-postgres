"""Tests for async pipeline mode (batching multiple queries)."""

import pytest

from pyro_postgres.async_ import Conn

from ..conftest import (
    cleanup_test_table_async,
    get_test_db_url,
    setup_test_table_async,
)


class TestAsyncPipelineBasic:
    """Test basic async pipeline functionality."""

    @pytest.mark.asyncio
    async def test_pipeline_basic_usage(self):
        """Test basic pipeline with exec and read_collect."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT $1::int", (1,))
            p.exec("SELECT $1::int", (2,))
            await p.sync()
            result1 = await p.read_collect()
            result2 = await p.read_collect()
        assert len(result1) == 1
        assert result1[0][0] == 1
        assert len(result2) == 1
        assert result2[0][0] == 2
        await conn.close()

    @pytest.mark.asyncio
    async def test_pipeline_read_first(self):
        """Test pipeline with read_first."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT $1::int", (42,))
            await p.sync()
            result = await p.read_first()
        assert result is not None
        assert result[0] == 42
        await conn.close()

    @pytest.mark.asyncio
    async def test_pipeline_read_first_no_results(self):
        """Test pipeline read_first with no results returns None."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)
        async with conn.pipeline() as p:
            p.exec("SELECT name FROM test_table WHERE age > $1", (1000,))
            await p.sync()
            result = await p.read_first()
        assert result is None
        await cleanup_test_table_async(conn)
        await conn.close()

    @pytest.mark.asyncio
    async def test_pipeline_read_drop(self):
        """Test pipeline with read_drop."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)
        async with conn.pipeline() as p:
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Alice", 30),
            )
            await p.sync()
            await p.read_drop()
        # Verify the insert happened
        result = await conn.query_first(
            "SELECT name FROM test_table WHERE name = 'Alice'"
        )
        assert result is not None
        assert result[0] == "Alice"
        await cleanup_test_table_async(conn)
        await conn.close()


class TestAsyncPipelineMultiple:
    """Test pipeline with multiple operations."""

    @pytest.mark.asyncio
    async def test_pipeline_multiple_queries(self):
        """Test pipeline with multiple queries."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            p.exec("SELECT 3::int", ())
            p.exec("SELECT 4::int", ())
            await p.sync()
            r1 = await p.read_first()
            r2 = await p.read_first()
            r3 = await p.read_first()
            r4 = await p.read_first()
        assert r1[0] == 1
        assert r2[0] == 2
        assert r3[0] == 3
        assert r4[0] == 4
        await conn.close()

    @pytest.mark.asyncio
    async def test_pipeline_insert_and_select(self):
        """Test pipeline with INSERT and SELECT operations."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)
        async with conn.pipeline() as p:
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Alice", 30),
            )
            p.exec(
                "INSERT INTO test_table (name, age) VALUES ($1, $2)",
                ("Bob", 25),
            )
            p.exec("SELECT COUNT(*) FROM test_table", ())
            await p.sync()
            await p.read_drop()
            await p.read_drop()
            count = await p.read_first()
        assert count[0] == 2
        await cleanup_test_table_async(conn)
        await conn.close()


class TestAsyncPipelineAsDict:
    """Test pipeline with as_dict parameter."""

    @pytest.mark.asyncio
    async def test_read_first_as_dict(self):
        """Test read_first with as_dict=True returns dictionary."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT 42 as answer, 'hello' as greeting", ())
            await p.sync()
            result = await p.read_first(as_dict=True)
        assert result is not None
        assert isinstance(result, dict)
        assert result["answer"] == 42
        assert result["greeting"] == "hello"
        await conn.close()

    @pytest.mark.asyncio
    async def test_read_collect_as_dict(self):
        """Test read_collect with as_dict=True returns list of dictionaries."""
        conn = await Conn.new(get_test_db_url())
        await setup_test_table_async(conn)
        await conn.exec_drop(
            "INSERT INTO test_table (name, age) VALUES ($1, $2)",
            ("Alice", 30),
        )
        await conn.exec_drop(
            "INSERT INTO test_table (name, age) VALUES ($1, $2)",
            ("Bob", 25),
        )
        async with conn.pipeline() as p:
            p.exec("SELECT name, age FROM test_table ORDER BY age", ())
            await p.sync()
            results = await p.read_collect(as_dict=True)
        assert len(results) == 2
        assert all(isinstance(r, dict) for r in results)
        assert results[0]["name"] == "Bob"
        assert results[0]["age"] == 25
        assert results[1]["name"] == "Alice"
        assert results[1]["age"] == 30
        await cleanup_test_table_async(conn)
        await conn.close()


class TestAsyncPipelineCleanup:
    """Test pipeline cleanup behavior."""

    @pytest.mark.asyncio
    async def test_cleanup_on_exit(self):
        """Test that unread operations are cleaned up on exit."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            await p.sync()
            # Only read the first, leave the second unread
            await p.read_first()
            # __aexit__ should drain the second
        # Connection should still be usable after cleanup
        result = await conn.query_first("SELECT 42 as answer")
        assert result[0] == 42
        await conn.close()

    @pytest.mark.asyncio
    async def test_cleanup_without_sync(self):
        """Test that cleanup handles pending operations without sync."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            p.exec("SELECT 1::int", ())
            p.exec("SELECT 2::int", ())
            # No sync(), no read - cleanup should handle this
        # Connection should still be usable after cleanup
        result = await conn.query_first("SELECT 42 as answer")
        assert result[0] == 42
        await conn.close()


class TestAsyncPipelineState:
    """Test pipeline state methods."""

    @pytest.mark.asyncio
    async def test_pending_count(self):
        """Test pending_count method."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            assert p.pending_count() == 0
            p.exec("SELECT 1::int", ())
            assert p.pending_count() == 1
            p.exec("SELECT 2::int", ())
            assert p.pending_count() == 2
            await p.sync()
            await p.read_first()
            assert p.pending_count() == 1
            await p.read_first()
            assert p.pending_count() == 0
        await conn.close()

    @pytest.mark.asyncio
    async def test_is_aborted_false(self):
        """Test is_aborted returns False for successful operations."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            assert p.is_aborted() is False
            p.exec("SELECT 1::int", ())
            await p.sync()
            assert p.is_aborted() is False
            await p.read_first()
            assert p.is_aborted() is False
        await conn.close()


class TestAsyncPipelineErrors:
    """Test pipeline error handling."""

    @pytest.mark.asyncio
    async def test_error_outside_context(self):
        """Test that operations fail outside context manager."""
        conn = await Conn.new(get_test_db_url())
        p = conn.pipeline()
        with pytest.raises(Exception):
            p.exec("SELECT 1::int", ())
        await conn.close()

    @pytest.mark.asyncio
    async def test_double_enter(self):
        """Test that entering twice raises error."""
        conn = await Conn.new(get_test_db_url())
        async with conn.pipeline() as p:
            with pytest.raises(Exception):
                await p.__aenter__()
        await conn.close()

    @pytest.mark.asyncio
    async def test_failed_read_keeps_pipeline_usable(self):
        """Test a failed read neither loses the pipeline nor later results."""
        conn = await Conn.new(get_test_db_url())
        for method in ("read_first", "read_collect", "read_drop"):
            async with conn.pipeline() as p:
                p.exec("SELECT 1/0")
                p.exec("SELECT 1")
                await p.sync()
                with pytest.raises(Exception, match="division by zero"):
                    await getattr(p, method)()
                assert p.is_aborted() is True
                assert p.pending_count() == 1
                with pytest.raises(Exception, match="aborted"):
                    await p.read_first()

                p.exec("SELECT 2")
                await p.sync()
                assert await p.read_first() == (2,)
            assert await conn.query("SELECT 3") == [(3,)]
        await conn.close()

    @pytest.mark.asyncio
    async def test_exit_after_failed_read(self):
        """Test the connection returns correct results after leaving on a failed read."""
        conn = await Conn.new(get_test_db_url())
        with pytest.raises(Exception, match="division by zero"):
            async with conn.pipeline() as p:
                p.exec("SELECT 1/0")
                p.exec("SELECT 1")
                await p.read_first()
        assert await conn.query("SELECT 3") == [(3,)]
        assert await conn.exec("SELECT 4") == [(4,)]
        await conn.close()
