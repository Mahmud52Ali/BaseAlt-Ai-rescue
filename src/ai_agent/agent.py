"""Run diagnosis, planning and operator-approved repair."""
from .diagnosis import run_diagnosis
from .planning import run_planning
from .repair import run_repair


def confirm_partial_planning() -> bool:
    print("Incomplete diagnosis. Only confirmed blockers will be considered.")
    answer = input("Plan a partial repair? (y/n): ").strip().lower()
    return answer == "y"


def confirm_repair() -> bool:
    answer = input("Start repair? (y/n): ").strip().lower()
    return answer == "y"


def run_agent(findings_path: str, repair_context) -> dict | None:
    diagnosis = run_diagnosis(findings_path)
    if not diagnosis["ok"]:
        print("Report error:", diagnosis["error"])
        return None

    decision = diagnosis["decision"]
    if decision == "REPORT_INCONCLUSIVE":
        print("Report is inconclusive. Some findings could not be verified.")
        return None
    if decision == "NO_BOOT_BLOCKERS":
        print("No boot-critical findings were confirmed.")
        return None
    if decision == "START_PARTIAL_REPAIR_PLANNING":
        if not confirm_partial_planning():
            print("Partial planning was cancelled.")
            return None
    elif decision != "START_REPAIR_PLANNING":
        print("Unknown diagnosis decision:", decision)
        return None

    blockers = diagnosis["blocking_findings"]
    plan = run_planning(blockers)
    if not plan["ok"]:
        print("Planning error:", plan["error"])
        return None
    if plan["decision"] != "PLANNING_COMPLETE":
        print("Planning is incomplete.")
        return None
    if not confirm_repair():
        print("Repair was cancelled.")
        return None

    # In the live image only this stage mounts the installed OS writable.
    with repair_context:
        return run_repair({"blocking_findings": blockers, "steps": plan["steps"]})
