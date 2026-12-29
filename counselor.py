"""A small, dependency-free campus counselor with two read-only tools."""
from dataclasses import dataclass
from typing import Any

CATALOG = {
    "IT101": {"course": "Introduction to Programming", "duration": "12 weeks",
              "prerequisites": ["Basic computer literacy"]},
    "DS201": {"course": "Data Structures", "duration": "16 weeks",
              "prerequisites": ["IT101 or equivalent", "Basic programming"]},
    "AI301": {"course": "Introduction to Artificial Intelligence", "duration": "14 weeks",
              "prerequisites": ["DS201 or equivalent", "Basic Python"]},
    "DB202": {"course": "Database Systems", "duration": "10 weeks",
              "prerequisites": ["Basic programming", "Relational data concepts"]},
    "NW210": {"course": "Computer Networks", "duration": "12 weeks",
              "prerequisites": ["Basic computer systems knowledge"]},
    "SE220": {"course": "Software Engineering", "duration": "8 weeks",
              "prerequisites": ["Basic programming"]},
}

# Strict schemas: only these fields are accepted by each tool.
TOOL_SCHEMAS = {
    "course_duration": {"required": {"course_code": str}, "optional": set()},
    "required_prerequisites": {"required": {"course_code": str}, "optional": set()},
}
ALLOWLIST = set(TOOL_SCHEMAS)


class ToolValidationError(ValueError):
    pass


def validate_arguments(tool_name: str, arguments: Any) -> dict:
    if tool_name not in TOOL_SCHEMAS:
        raise ToolValidationError(f"Unknown tool: {tool_name}")
    if not isinstance(arguments, dict):
        raise ToolValidationError("Arguments must be a dictionary.")
    schema = TOOL_SCHEMAS[tool_name]
    required = schema["required"]
    missing = set(required) - set(arguments)
    extra = set(arguments) - set(required) - schema["optional"]
    if missing:
        raise ToolValidationError(f"Missing argument(s): {', '.join(sorted(missing))}")
    if extra:
        raise ToolValidationError(f"Unexpected argument(s): {', '.join(sorted(extra))}")
    for field, expected_type in required.items():
        if not isinstance(arguments[field], expected_type) or not arguments[field].strip():
            raise ToolValidationError(f"{field} must be a non-empty {expected_type.__name__}.")
    return arguments


def course_duration(course_code: str) -> str:
    record = CATALOG.get(course_code.upper())
    return record["duration"] if record else f"Course code {course_code} was not found."


def required_prerequisites(course_code: str) -> str:
    record = CATALOG.get(course_code.upper())
    if not record:
        return f"Course code {course_code} was not found."
    return "; ".join(record["prerequisites"])


def dispatch(tool_name: str, arguments: Any) -> str:
    args = validate_arguments(tool_name, arguments)
    # Only read operations are exposed.
    return {
        "course_duration": course_duration,
        "required_prerequisites": required_prerequisites,
    }[tool_name](**args)


def plain_pipeline(question: str) -> str:
    """Three explicit Python steps: normalize -> route -> execute."""
    normalized = question.strip().upper()
    if "DURATION" in normalized or "HOW LONG" in normalized:
        tool = "course_duration"
    elif "PREREQUISITE" in normalized:
        tool = "required_prerequisites"
    else:
        return "I can answer course duration or prerequisite questions. Please include a course code."
    code = next((c for c in CATALOG if c in normalized), None)
    if not code:
        return "Please provide a valid course code, such as IT101."
    return dispatch(tool, {"course_code": code})


@dataclass
class Step:
    name: str


class MiniFrameworkPipeline:
    """Framework-style composition without a third-party dependency."""
    def __init__(self):
        self.steps = [self.normalize, self.route, self.execute]

    @staticmethod
    def normalize(question):
        return {"question": question.strip().upper()}

    @staticmethod
    def route(state):
        q = state["question"]
        tool = ("course_duration" if ("DURATION" in q or "HOW LONG" in q)
                else "required_prerequisites" if "PREREQUISITE" in q else None)
        code = next((c for c in CATALOG if c in q), None)
        return {**state, "tool": tool, "course_code": code}

    @staticmethod
    def execute(state):
        if not state["tool"]:
            return "I can answer course duration or prerequisite questions. Please include a course code."
        if not state["course_code"]:
            return "Please provide a valid course code, such as IT101."
        return dispatch(state["tool"], {"course_code": state["course_code"]})

    def invoke(self, question):
        state = question
        for step in self.steps:
            state = step(state)
        return state


def safe_format(template: str, values: dict) -> str:
    """Use named placeholders; literal braces in question text are doubled."""
    return template.format(**values)


def parse_counselor_response(payload: dict) -> dict:
    required = {"answer", "source"}
    missing = required - set(payload)
    if missing:
        raise ValueError(f"Missing response field(s): {', '.join(sorted(missing))}")
    if not all(isinstance(payload[k], str) and payload[k].strip() for k in required):
        raise ValueError("answer and source must be non-empty strings.")
    return {"answer": payload["answer"], "source": payload["source"]}


def two_step_transform(text: str, first_stage=None) -> str:
    """Step 1 extracts a course code; step 2 formats a response."""
    extract = first_stage if first_stage is not None else (
        lambda value: next((c for c in CATALOG if c in value.upper()), "")
    )
    code = extract(text)
    if not code:
        return "I couldn't identify a course code. Please provide one (for example, DS201)."
    return f"Course identified: {code}. Ask me for its duration or prerequisites."


def bounded_agent(question: str, max_tool_calls: int = 2) -> dict:
    """Simple bounded agent: at most two read-only calls, then fallback."""
    if max_tool_calls < 0:
        raise ValueError("max_tool_calls cannot be negative")
    q = question.upper()
    code = next((c for c in CATALOG if c in q), None)
    intents = []
    if "DURATION" in q or "HOW LONG" in q:
        intents.append("course_duration")
    if "PREREQUISITE" in q:
        intents.append("required_prerequisites")
    if not code or not intents:
        return {"answer": "I can help with course duration and prerequisites. Ask about a course code such as AI301.",
                "tool_calls": 0}
    results = []
    for tool in intents[:max_tool_calls]:
        results.append(f"{tool}: {dispatch(tool, {'course_code': code})}")
    return {"answer": " | ".join(results) if results else "No tool call was made.",
            "tool_calls": len(results)}
