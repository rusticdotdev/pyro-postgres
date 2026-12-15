# Pipelining

Pipelining is an advanced feature to reduce the client-side waiting and the number of network round trips.

Use `conn.exec_batch` for executing many homogeneous queries, \
and `conn.pipeline` for executing many heterogenous queries.

```py
with conn.pipeline() as p:
    p.exec("SELECT ...")  # no network packet is sent
    p.exec("INSERT ...")  # no network packet is sent
    p.exec("INSERT ...")  # no network packet is sent
    p.sync()

    # The buffered commands are sent when the next response is requested.
    rows = p.read_collect()
    p.read_drop()  # read the second response
    p.read_drop()

    p.exec("UPDATE ...")
    p.exec("INSERT ...")
    p.exec("SELECT ...")

    # Pipeline.__exit__ sends the pending queries with SYNC.
    # The responses for those queries are read and dropped.
```

It is recommended to prepare a set of statements before entering the pipeline.

```py
stmt1, stmt2, stmt3 = conn.prepare_batch([
      "SELECT ...",
      "INSERT ...",
      "INSERT ...",
  ])

with conn.pipeline() as p:
    p.exec(stmt1, params)
    p.exec(stmt2, params)
    p.exec(stmt3, params)

    p.sync()

    rows = p.read_collect()
    p.read_drop()
    p.read_drop()
```
