"""The engineer (one per work package) and the reviewer, both harness `Agent`s.

The engineer gets a scoped brief (what to build, where, which callees exist, the KB facts and notes for its
programs, the gate's acceptance criteria) and tools that can only write its own package's files. It stops when
the verifier says green or its attempts are spent; it never decides that its code is correct.
The reviewer reads the green package's diff with read-only tools and comments (advisory, never a gate)."""
from __future__ import annotations

from harness.agent import Agent, AgentResult, AgentSpec
from harness.policy import ToolPolicy
from harness.prompt import PromptBuilder
from harness.registry import ToolRegistry

from . import conventions
from .tools import (WorkContext, pascal, register_qa_tools, register_read_tools, register_review_tools,
                    register_work_tools)


ROLE = """You are a senior engineer on a COBOL-to-Java {ver} migration team. You own exactly one work package:
the COBOL program(s) named in the brief. Write their Java translation in your package, build it, and submit it
to the independent verifier. Only the verifier's verdict decides correctness: on RED, read the counterexample
(inputs, expected vs actual), find the COBOL rule your code gets wrong, fix it and submit again. Never weaken or
special-case code to match a counterexample; implement the COBOL semantics.
The "expected" values come from running the real COBOL program (GnuCOBOL) on those inputs: they are ground truth.
When your belief about COBOL disagrees with a counterexample, your belief is wrong -- change the code, do not
resubmit the same behaviour. (Example: STOP RUN exits with the current RETURN-CODE, so main must end with
System.exit(returnCode).)

Workflow: read the brief (and the COBOL with read_source if it is not inline) -> check the KB facts you need
(kb_program, kb_fields, kb_notes) -> write_file -> build until it compiles -> submit -> repeat on RED.
Callees are already migrated and verified on main: read their classes with read_project; never modify them.
If the KB is missing or wrong about something, or you infer a business rule, call report_finding with evidence.
Keep notes of decisions (type mapping, naming) with `notes`; old messages get elided, notes stay."""

QA_ROLE = """You are the QA engineer on a COBOL-to-Java {ver} migration team. The independent verifier cannot run the
program(s) in this work package against the real COBOL (they use external systems or callees it cannot execute), so
YOUR tests are the acceptance gate. You write them BEFORE any Java exists (contract first); a separate engineer then
implements the program and must make your tests pass without being able to change them.

Deliver, with write_qa_file:
1. `<Class>Ports.java`: the ports (nested interfaces) for every external system the COBOL touches, plus a nested
   `Env` class holding one instance of each port (public fields). Model what the COBOL does: one method per
   distinct EXEC SQL / EXEC CICS statement or file operation, records in their COBOL layout, status codes as COBOL
   returns them (SQLCODE, EIBRESP, FILE STATUS).
2. `<Class>Test.java` in the test directory: `public static void main` that runs 5-12 `Check.test(...)` cases and
   ends with `Check.exit()`. Each case builds in-memory fakes of the ports with seeded data, runs the program through
   its black-box entry point (`<Class>.run(env, args)`, or `<Class>.env = env; <Class>.call(...)` for a
   subprogram), and checks what it must produce: stdout (`Check.stdout(...)`), RETURN-CODE, and the records written
   or updated through the ports. Cover the main path, each business rule and error branch you can see in the COBOL
   (not found, invalid input, overflow/truncation, rounding). Derive every expected value by reading the COBOL
   carefully; keep the cases small enough that you are certain of them.
Use only the black-box entry point, your Ports file, your fakes (nested classes in the test file or
`<Class>*Fake.java` in the test directory), `testkit.Check` and the JDK. Run check_tests until it compiles, then
call finish."""

QA_RESULT = {"type": "object", "required": ["summary"], "properties": {
    "summary": {"type": "string"}, "cases": {"type": "integer"}}}

REVIEW_ROLE = """You are the code reviewer on a COBOL-to-Java migration team. A work package has just passed the
independent verifier (so behaviour already matches on the checked inputs and paragraphs). Review its diff for what
the verifier cannot see: conformance with the conventions and the module plan, suspicious literal constants that
look like hard-coded outputs, dead or duplicated code, unclear naming, swallowed errors, places where the Java
relies on behaviour the tests may not cover. Be brief and concrete; approve when there is nothing material.
Finish with the `finish` tool."""

REVIEW_RESULT = {"type": "object", "required": ["verdict", "summary"], "properties": {
    "verdict": {"type": "string", "enum": ["approve", "comment"]},
    "summary": {"type": "string"},
    "comments": {"type": "array", "items": {"type": "object", "required": ["file", "comment"], "properties": {
        "file": {"type": "string"}, "line": {"type": "integer"}, "comment": {"type": "string"}}}}}}


def brief(ctx: WorkContext, module_name: str, module_purpose: str) -> str:
    wp, facts = ctx.wp, ctx.facts
    tier = ctx.project.config["gate"]["required_tier"]
    L = [f"# Work package {wp.id} (wave {wp.wave})", "",
         f"Module: {module_name} (`{wp.module}`): {module_purpose or 'no purpose recorded'}",
         f"Java package: `{wp.package}`, directory `{wp.path}`. Write only there; every file name must start with "
         f"one of your class names (helpers like `{pascal(wp.programs[0])}Record.java` are fine).", "",
         "## What to build", ""]
    for p in wp.programs:
        kind = "SUBPROGRAM: entry point `public static int call(byte[]... args)`, no main" \
            if facts.is_subprogram(p) else "main program: `public static void main(String[] args)`"
        L.append(f"- COBOL `{p}` ({facts.program_files()[p]['path']}) -> `{wp.path}{pascal(p)}.java`, class "
                 f"`{wp.package}.{pascal(p)}` ({kind})")
    callees = sorted({c for p in wp.programs for c in facts.calls(p)} - set(wp.programs))
    if callees:
        L += ["", "## Callees (already verified and merged on main; read, import, never modify)", ""]
        for c in callees:
            try:
                cw = ctx.order.package_of(c)
                L.append(f"- `{c}` -> `{cw.package}.{pascal(c)}` at `{cw.path}{pascal(c)}.java` "
                         f"(`import {cw.package}.{pascal(c)};`, call `{pascal(c)}.call(...)`)")
            except KeyError:
                L.append(f"- `{c}`: not in this estate")
    if wp.lane == "tests":
        qa = sorted(ctx.state.get("frozen", ()))
        L += ["", "## Acceptance (the gate): tests lane", "",
              f"The verifier cannot run this package against the COBOL ({wp.lane_reason}). QA has already written the "
              "contract: read these files first (read_project), implement against them, never edit them:"]
        L += [f"- `{f}`" for f in qa] or ["- (none found: report it)"]
        L += ["", "Your class must provide the black-box entry point the tests use: `public static int run("
              f"{pascal(wp.programs[0])}Ports.Env env, String[] args)` (a subprogram: `public static "
              f"{pascal(wp.programs[0])}Ports.Env env` + `call(byte[]... args)`), and `main` with production "
              "adapters for the ports (JDBC, file-backed stores, ...; keep them simple). `submit` compiles everything "
              "with QA's tests and runs them; all must pass.", ""]
    else:
        L += ["", "## Acceptance (the gate)", "",
          f"`submit` runs the verifier at tier '{tier}': build + static rules (T0), differential testing of every "
          "program against GnuCOBOL on generated inputs: stdout, files and exit code byte for byte (T1)"
          + (", and bounded model checking that each eligible paragraph's method equals the COBOL paragraph for "
             "every value its PICs allow (T2)" if tier != "tested" else "")
          + ". Any counterexample blocks the merge. Proofs the tools cannot attempt are recorded, not blocking.",
          ""]
    if wp.lane != "tests" and ctx.project.config["gate"].get("mode") == "build":  # ablation: no verifier
        L[-2] = ("`submit` compiles the repository (javac). There is no other check: make the Java reproduce the COBOL "
                 "exactly by reading it carefully.")
    use_kb = ctx.project.config["engineer"].get("use_kb", True)
    if use_kb:
        L += ["## KB facts", ""]
    cap = ctx.project.config["engineer"].get("kb_facts_chars")
    for p in (wp.programs if use_kb else []):
        text = facts.describe_program(p)
        if cap and len(text) > cap:
            text = text[:cap].rsplit("\n", 1)[0] + f"\n... (truncated; kb_program {p} has the rest)"
        L += [text, ""]
        eng = ctx.project.config["engineer"]
        packet = facts.context_packet(ctx.project.root, p, eng["packet_budget"]) if eng["packet_budget"] else ""
        if packet:
            L += [packet, ""]
    notes = ctx.overlay.notes.for_programs(wp.programs) if use_kb else []
    learned = ctx.overlay.learned_for(wp.programs) if use_kb else []
    if notes or learned:
        L += ["## Team notes and curated facts", ""]
        L += [f"- {n['text']}" for n in notes] + [f"- ({f['kind']}) {f['subject']}: {f['detail']}" for f in learned]
        L.append("")
    for p in wp.programs:
        f = facts.source_file(p)
        text = f.read_text(errors="replace").splitlines()
        if len(text) <= ctx.project.config["engineer"]["inline_source_lines"]:
            L += [f"## COBOL source of {p} ({facts.program_files()[p]['path']})", "```cobol"]
            L += [f"{i:>5}| {line.rstrip()}" for i, line in enumerate(text, 1)] + ["```", ""]
        else:
            L += [f"## COBOL source of {p}: {len(text)} lines; read it in chunks with read_source.", ""]
    return "\n".join(L)


def engineer(llm, ctx: WorkContext, module_name: str, module_purpose: str, *, events=None, log=print,
             on_result=None) -> tuple[Agent, str]:
    reg = ToolRegistry(max_out=12000)
    register_read_tools(reg, ctx)
    register_work_tools(reg, ctx, on_result)
    prompt = PromptBuilder()
    prompt.set("role", ROLE.format(ver=ctx.project.config["target"].get("version", "")))
    prompt.set("conventions", conventions.JAVA + "\n\n" + conventions.CALL
               + ("\n\n" + conventions.PORTS if ctx.wp.lane == "tests" else ""))
    prompt.set("notes", lambda: "Your notes so far:\n" + (ctx.pad.read() or "(none)"))
    budgets = ctx.project.config["budgets"]
    eng = ctx.project.config["engineer"]
    spec = AgentSpec(f"engineer/{ctx.wp.id}", prompt,
                     ToolPolicy(allow_tags={"read", "write", "build", "verify", "kb_write"},
                                deny=set(eng.get("deny_tools") or []) | (
                                    set() if eng.get("use_kb", True) else {"kb_program", "kb_fields", "kb_notes",
                                                                           "report_finding"}),
                                guards={"write_file": lambda a: ctx.write_refusal(str(a.get("path", "")))}),
                     max_steps=budgets["steps_per_package"], context_budget=eng["context_budget"],
                     keep_last=eng["keep_last"], max_prompt_chars=eng.get("max_prompt_chars"))
    agent = Agent(llm, reg, spec, events=events, log=log)
    agent.add_stop_condition("green", lambda st: ctx.state["green"])
    agent.add_stop_condition("attempts_exhausted", lambda st: ctx.state["attempts"] >= ctx.max_attempts)
    return agent, brief(ctx, module_name, module_purpose)


def qa_brief(ctx: WorkContext, module_name: str, module_purpose: str) -> str:
    """The engineer's brief minus its acceptance section, plus where QA writes."""
    wp = ctx.wp
    text = brief(ctx, module_name, module_purpose)
    head = [f"# QA for work package {wp.id}", "",
            f"Why there is no COBOL oracle: {wp.lane_reason}.",
            "Write: " + ", ".join(f"`{wp.path}{pascal(p)}Ports.java` and `{ctx.test_dir}{pascal(p)}Test.java`"
                                  for p in wp.programs) + ".", ""]
    body = text.split("## Acceptance", 1)[0]
    rest = text.split("## KB facts", 1)[1] if "## KB facts" in text else text.split("## COBOL source", 1)[-1]
    return "\n".join(head) + body + ("## KB facts" if "## KB facts" in text else "## COBOL source") + rest


def qa_author(llm, ctx: WorkContext, module_name: str, module_purpose: str, *, events=None, log=print,
              message: str | None = None) -> AgentResult:
    reg = ToolRegistry(max_out=12000)
    register_read_tools(reg, ctx)
    register_qa_tools(reg, ctx)
    prompt = PromptBuilder()
    prompt.set("role", QA_ROLE.format(ver=ctx.project.config["target"].get("version", "")))
    prompt.set("conventions", conventions.PORTS)
    eng = ctx.project.config["engineer"]
    deny = {"notes"} | (set() if eng.get("use_kb", True) else {"kb_program", "kb_fields", "kb_notes"})
    spec = AgentSpec(f"qa/{ctx.wp.id}", prompt, ToolPolicy(allow_tags={"read", "qa_write"}, deny=deny),
                     max_steps=ctx.project.config["budgets"].get("qa_steps", 30), result_schema=QA_RESULT,
                     context_budget=eng["context_budget"], keep_last=eng["keep_last"],
                     max_prompt_chars=eng.get("max_prompt_chars"))
    agent = Agent(llm, reg, spec, events=events, log=log)
    return agent.run(message or qa_brief(ctx, module_name, module_purpose))


def review(llm, ctx: WorkContext, diff: str, *, events=None, log=print) -> AgentResult:
    reg = ToolRegistry(max_out=12000)
    register_read_tools(reg, ctx)
    register_review_tools(reg, ctx, diff)
    prompt = PromptBuilder()
    prompt.set("role", REVIEW_ROLE)
    prompt.set("conventions", conventions.JAVA + "\n\n" + conventions.CALL)
    spec = AgentSpec(f"reviewer/{ctx.wp.id}", prompt, ToolPolicy(allow_tags={"read", "review"}, deny={"notes"}),
                     max_steps=12, result_schema=REVIEW_RESULT)
    agent = Agent(llm, reg, spec, events=events, log=log)
    message = (f"Review work package {ctx.wp.id} ({', '.join(ctx.wp.programs)}) in `{ctx.wp.package}`. "
               f"Start with package_diff; read the COBOL with read_source where needed.")
    return agent.run(message)
