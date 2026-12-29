import json

from .session import request_report, run_tools, start_session
from .tools.schemas import REPAIR_REPORT_TOOL_SCHEMA, REPAIR_TOOLS_SCHEMA

SYSTEM_PROMPT = (
    "You are a Linux recovery repair agent.\n"
    "The input contains confirmed boot-blocking problems and a proposed repair plan.\n"
    "Your task is to repair the current system using read_file and execute_cmd_wr.\n"
    "The diagnosis describes the goal; the proposed plan is guidance, not a mandatory checklist.\n"
    "Inspect the actual system state, execute suitable commands, observe their results, "
    "and adapt your approach whenever a command or assumption fails.\n"
    "A failed command is not the end of the repair: use its output to choose the next action.\n"
    "Continue until you believe the problem is repaired or no useful action remains.\n"
    "Verify the final system state when possible, then report your own conclusion.\n"
)


def request_repair_report(messages):
    instruction = (
        "Submit the final repair result using submit_repair_report. "
        "State whether you believe the problem was repaired and summarize "
        "what happened."
    )
    return request_report(messages, REPAIR_REPORT_TOOL_SCHEMA, instruction, "REPAIR_REPORT_FAILED")


def run_repair(workflow_results: dict) -> dict | None:
    print("=== [STAGE 3] Repairing system ===")
    task = (
        "Repair the confirmed problems using the proposed plan as guidance: "
        + json.dumps(workflow_results, ensure_ascii=False)
    )
    messages = start_session(SYSTEM_PROMPT, task)
    if not run_tools(messages, REPAIR_TOOLS_SCHEMA):
        return None

    result = request_repair_report(messages)
    print("\n=== REPAIR SUMMARY (STAGE 3) ===")
    if result["ok"]:
        print(result["decision"])
        print(result["summary"])
    else:
        print("Repair report error:", result["error"])
    return result
