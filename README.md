# Paper Performance Profiles

Two reviewable configuration profiles for **Paper 1.21.11**. Use **Balanced** for a typical survival setup or **Compact** when a small server has a limited CPU or disk budget. Both reduce the distance and chunk workload relative to Paper's defaults.

| Setting | Balanced | Compact |
| --- | ---: | ---: |
| View distance in chunks | 8 | 6 |
| Simulation distance in chunks | 6 | 4 |
| Chunk generations per player per second | 16 | 8 |
| Chunk loads per player per second | 80 | 55 |
| Chunks sent per player per second | 60 | 40 |
| Autosaved chunks per world per tick | 20 | 16 |

The tradeoffs are shorter simulation range, slower terrain delivery during fast exploration and more ticks needed to save a large queue. Farms that rely on ticking far from a player can behave differently. The chunk rates are per-player caps. They do not cap total server throughput.

## Preview a profile

Requires Python 3.11+.

~~~sh
python -m pip install -r requirements.txt
python -m paper_perf balanced
python -m paper_perf compact --server sandbox-server
python -m paper_perf balanced --server sandbox-server --world-config sandbox-server/world/paper-world.yml
python -m unittest -v
~~~

The planner reads only the three named configuration files and any supplied world overrides. Its JSON report describes the six tracked settings and omits unrelated configuration values. It never writes to the server folders. Pass more than one world config to identify explicit overrides by input order. The planner supports UTF-8 Java properties and ordinary Paper YAML mappings.

## Apply one change set

1. Save copies of the three configuration files and collect a baseline while the relevant workload is active. Paper recommends the bundled spark profiler. Keep links to any real profiler reports private unless you intend to share them.
2. Stop a test server and merge only the keys from one folder under [profiles](profiles). Place YAML keys inside the existing sections. Keep the rest of each generated server file intact.
3. Start Paper and compare p95 MSPT, player count and workload. Observe terrain delivery during exploration and check farms at the new simulation distance. Reduce autosave limits only if measurements show save bursts are part of the issue.
4. Restore the saved files and restart to roll back. Per-world overrides can take precedence over the world defaults file.

The fragments do not adjust authentication, proxy secrets, mob caps, redstone behavior, JVM flags or world data. These are starting profiles and make no TPS guarantee.

Both profiles were loaded on isolated Paper 1.21.11 build 132 servers. All six values were checked against the live configuration and the files saved by Paper. This check covers configuration loading without benchmarking a live workload.

[Paper server properties](https://docs.papermc.io/paper/reference/server-properties/) · [Global configuration](https://docs.papermc.io/paper/reference/global-configuration/) · [World configuration](https://docs.papermc.io/paper/reference/world-configuration/) · [Profiling](https://docs.papermc.io/paper/profiling/)
