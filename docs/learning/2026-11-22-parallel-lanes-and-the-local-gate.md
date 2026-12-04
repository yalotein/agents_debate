# 2026-11-22 · Parallel lanes and the local gate

Lessons from running rescue Waves 6, 7, 9 and an agents_memory lane side by side, each in its
own git worktree, on the 2026-11-21 [rescue plan](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
Each one cost time.

1. **Shared machine resources are part of the gate.** Every container-audit run left its
   previous ~1 GB image dangling. One lane gating now and then never noticed; four lanes
   filled Docker's disk and both repos' gates failed with "no space left on device" deep
   inside a container, reported as "not ready after 60 s". Fix: a step that builds an image
   removes the one it replaced, tags are per checkout, and a container that will not start
   shows its own log (NEW-195). Give each lane its own database port too
   (`AD_GATE_PG_PORT`, `GATE_PG_PORT`).
2. **A clean sync is a test.** The review worktree passed for days on tools and a sibling
   package installed by hand. `uv sync --all-extras --frozen` removed them: the gate turned
   INCOMPLETE (pip-audit, build) and two tests failed (they import agents_memory). Run the gate
   after a clean sync before calling an environment green (NEW-178, NEW-197).
3. **One lane's rename is every lane's break.** agents_memory renamed its package while three
   agents_debate lanes ran their tier-2 gate against that checkout. A checkout alias kept them
   running; the switch waits until no gate is running, then moves both sides together.
4. **Cherry-pick changes hashes.** Records written from a lane's commit ids point nowhere once
   the lane is cherry-picked; map old to new before writing the findings register.
5. **A debater's CLI login is not your shell's.** Debaters run with `--setting-sources ""`;
   a login kept in Claude settings is invisible to them while `claude auth status` reports it.
   A second process got "Not logged in" behind a bare "exit status 1" (NEW-170, NEW-174).
