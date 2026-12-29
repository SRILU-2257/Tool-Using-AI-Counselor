"""Execute acceptance checks and write real outcomes to evaluation.csv."""
import csv
from pathlib import Path
from counselor import (
    CATALOG, dispatch, ToolValidationError, plain_pipeline, MiniFrameworkPipeline,
    safe_format, parse_counselor_response, two_step_transform, bounded_agent,
)

tests = []
def expect_error(fn, detail):
    try:
        fn()
    except (ToolValidationError, ValueError):
        return detail
    raise AssertionError("Expected validation error was not raised")

def check(test_id, description, fn):
    try:
        detail = fn()
        tests.append([test_id, description, "PASS", str(detail)])
    except Exception as exc:
        tests.append([test_id, description, "FAIL", f"{type(exc).__name__}: {exc}"])

def expect(condition, detail):
    if not condition:
        raise AssertionError(detail)
    return detail

check("T01", "At least four fictional catalog records",
      lambda: expect(len(CATALOG) >= 4, f"{len(CATALOG)} records present"))
check("T02", "Course duration tool returns catalog duration",
      lambda: expect(dispatch("course_duration", {"course_code": "IT101"}) == "12 weeks", "IT101 = 12 weeks"))
check("T03", "Prerequisite tool returns prerequisites",
      lambda: expect("Basic programming" in dispatch("required_prerequisites", {"course_code": "DS201"}), "DS201 prerequisites returned"))
check("T04", "Dispatcher rejects missing argument",
      lambda: expect_error(lambda: dispatch("course_duration", {}), "missing course_code rejected"))
check("T05", "Dispatcher rejects unexpected argument",
      lambda: expect_error(lambda: dispatch("course_duration", {"course_code":"IT101", "admin":True}), "extra field rejected"))
check("T06", "Plain and framework pipelines produce same answer",
      lambda: expect(plain_pipeline("What is the duration of IT101?") == MiniFrameworkPipeline().invoke("What is the duration of IT101?"), "outputs match"))
check("T07", "Prompt template handles literal braces in question",
      lambda: expect("x{y}" in safe_format("Question: {question}", {"question":"What does x{{y}} mean?".replace("{{","{").replace("}}","}")}), "brace-containing text preserved"))
check("T08", "Parser rejects response with missing field",
      lambda: expect_error(lambda: parse_counselor_response({"answer":"12 weeks"}), "missing source rejected"))
check("T09", "Two-step workflow handles empty first-stage output",
      lambda: expect("couldn't identify" in two_step_transform("unknown request", first_stage=lambda _: ""), "fallback returned"))
check("T10", "Allowlist rejects unknown action",
      lambda: expect_error(lambda: dispatch("delete_course", {"course_code":"IT101"}), "unknown action rejected"))
check("T11", "Agent handles both intents using no more than two calls",
      lambda: expect(bounded_agent("Give duration and prerequisites for AI301")["tool_calls"] <= 2, "call count bounded"))
check("T12", "Agent gives fallback for unknown question",
      lambda: expect(bounded_agent("Can I get a scholarship?")["tool_calls"] == 0, "unknown intent fallback returned"))

out = Path(__file__).with_name("evaluation.csv")
with out.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["test_id", "test_description", "actual_result", "observed_output"])
    writer.writerows(tests)

print(f"Executed {len(tests)} tests: {sum(t[2]=='PASS' for t in tests)} passed, {sum(t[2]=='FAIL' for t in tests)} failed.")
for row in tests:
    print(f"{row[0]} {row[2]} - {row[1]}: {row[3]}")
