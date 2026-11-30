"""End-to-end COBOL migration: KB -> plan -> orchestrated, verified edits -> migrated repo.

    project.py       run directory layout, config, persistent state
    notes.py         user notes -> KB overlay
    kbstage.py       Phase 0 build, scope (what can be migrated), KB overlay (notes, findings, learned facts)
    planstage.py     architecture plan (planner part 1) + migration order (part 2)
    gitops.py        the migrated repo, worktrees, merges (one lock)
    scaffold.py      wave 0: AGENTS.md, build script, module packages
    gate.py          the verifier gate (snapshot -> verifier -> verdict + feedback)
    tools.py         engineer / reviewer tools (KB first, scoped source, guarded writes)
    engineer.py      the engineer and reviewer agents (harness Agent)
    orchestrator.py  deterministic scheduler: waves, worktrees, gate, merge, module gates, curator
    ledger.py        verification ledger and REPORT.md
    llms.py          LLM adapters (groq, openai-compatible, anthropic, replay)
    replay.py        deterministic stand-in LLM for demos and tests
    cli.py           `bin/migrate run|resume|status|report`
"""
