import json

from .session import request_report, run_tools, start_session
from .tools.schemas import PLAN_TOOL_SCHEMA, TOOLS_SCHEMA

SYSTEM_PROMPT = (
    "You are an AI agent responsible for planning repairs based on "
    "diagnosis results. Use the provided tools to assist in your planning. "
    "When you have enough evidence to create a complete repair plan, "
    "stop calling tools and return a short final response. "
    "Do not continue inspecting unrelated system state. "
    "The orchestrator will then request the structured planning report."
    " Use at most three tool rounds. Avoid global searches. Prefer backing up "
    "and disabling a faulty local override to altering vendor files. "
    "Plan offline verification. Leave real boot verification to the operator."
)


def request_verification_plan(messages):
    instruction = (
        "Submit the final repair plan using submit_planning_report. "
        "Set complete=true if the plan covers every confirmed problem and is ready "
        "for execution. Complete does not mean that the repair steps were already executed."
    )
    return request_report(messages, PLAN_TOOL_SCHEMA, instruction, "PLAN_FAILED")


def run_planning(diagnosis_result: list) -> dict:
    task = "Diagnosis result: " + json.dumps(diagnosis_result, ensure_ascii=False)
    messages = start_session(SYSTEM_PROMPT, task)
    run_tools(messages, TOOLS_SCHEMA, max_steps=3)
    result = request_verification_plan(messages)
    print("\n=== PLAN (STAGE 2) ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result
