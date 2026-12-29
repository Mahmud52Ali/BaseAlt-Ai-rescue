import json

from .session import request_report, run_tools, start_session
from .tools.schemas import REPORT_TOOL_SCHEMA, TOOLS_SCHEMA

SYSTEM_PROMPT = (
    "You are a Linux recovery verification agent.\n"
    "Your task is to verify every finding listed in the findings file.\n"
    "Use that file only as the list of problems to verify.\n"
    "Do not search for new problems and do not propose repairs.\n"
    "\n"
    "Use target_boot.boot_id from the findings file when examining logs.\n"
    "Historical boot logs must be accessed using journalctl -b BOOT_ID.\n"
    "Never search /var/log for a file containing the boot ID.\n"
    "Never use /var/log/boot.log.\n"
    "Never use old files from /var/log/alt-ai-rescue/cases.\n"
    "Do not request the entire journal. Filter it by unit, priority, "
    "message pattern, or number of records.\n"
    "\n"
    "Use commands such as:\n"
    "journalctl -b BOOT_ID -u UNIT -n 50 --no-pager -o cat\n"
    "journalctl -b BOOT_ID -p err -n 100 --no-pager -o cat\n"
    "journalctl -b BOOT_ID --grep=PATTERN -n 50 --no-pager -o cat\n"
    "\n"
    "Use read_file for relevant configuration files such as /etc/fstab.\n"
    "Use execute_cmd_r only for read-only verification commands.\n"
    "Do not use shell redirections such as 2>&1.\n"
    "Never repeat an identical tool call or command.\n"
    "\n"
    "If a command fails or returns empty output, do not repeat it.\n"
    "Try one different verification method.\n"
    "If evidence is still unavailable, mark the finding UNKNOWN and continue.\n"
    "\n"
    "If a finding has count greater than 1, it represents repeated occurrences "
    "of the same error pattern. Verify the pattern once.\n"
    "\n"
    "For every input finding return exactly one result.\n"
    "Set verdict to CONFIRMED, REFUTED, or UNKNOWN.\n"
    "Set boot_critical to YES, NO, or UNKNOWN.\n"
    "Evidence must contain the exact command or file examined, the relevant "
    "observed output, and an explanation of what it proves.\n"
    "Do not finish until every input finding has a result.\n"
    "You have six tool rounds. Prioritize direct evidence for boot and login failures. "
    "Stop calling tools as soon as evidence is sufficient, and mark remaining "
    "unverified findings UNKNOWN. Do not write the report in plain text."
)


def request_verification_report(messages):
    instruction = (
        "Submit your final analysis using submit_verification_report. "
        "Set complete=false if any finding was not checked."
    )
    return request_report(messages, REPORT_TOOL_SCHEMA, instruction, "REPORT_FAILED")


def run_diagnosis(findings_path: str = "findings.json"):
    print("=== [STAGE 1] Verifying findings ===")
    task = (
        f"Read {findings_path} and verify every finding. "
        "Use the available tools as needed. Return a final verdict for each finding."
    )
    messages = start_session(SYSTEM_PROMPT, task)
    run_tools(messages, TOOLS_SCHEMA, max_steps=6)
    result = request_verification_report(messages)
    print("\n=== DIAGNOSIS (STAGE 1) ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result
