# Not a valid result

The Claude Code arm's task file (`bench/claude_code_arm.sh`) says "Programs using EXEC SQL / EXEC CICS / indexed files
may be skipped". Every GenApp program uses one of them, so Haiku skipped all 31 (17 s, $0.01, no Java). The harness arms
migrate these programs in the tests lane, so this arm did not do the same task. Do not compare it with `harness` or
`no-kb`. Rerun after the arm's task file is changed for tests-lane datasets.
