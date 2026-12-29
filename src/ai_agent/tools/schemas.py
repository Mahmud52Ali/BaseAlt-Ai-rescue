"""Tool descriptions and argument schemas sent to the model."""

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Прочитать содержимое файла в Linux (например: /etc/fstab, /var/log/syslog, findings.json).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Абсолютный или относительный путь к файлу"}
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_cmd_r",
            "description": (
                "Execute an allowed read-only Linux command. "
                "Shell operators and redirections such as >, 2>, ||, && and ; "
                "are not supported. Stderr is returned automatically. "
                "Prefer filtered journalctl commands."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Команда для выполнения"}
                },
                "required": ["command"]
            }
        }
    }
]

REPAIR_TOOLS_SCHEMA = [
    TOOLS_SCHEMA[0],
    {
        "type": "function",
        "function": {
            "name": "execute_cmd_wr",
            "description": (
                "Run a shell command in the installed OS after operator approval. "
                "Pipes, redirections, command chains, and commands that modify "
                "the system are allowed. Stderr and the exit code are returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute",
                    }
                },
                "required": ["command"],
            },
        },
    },
]

REPORT_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "submit_verification_report",
        "description": "Submit the final verification report.",
        "parameters": {
            "type": "object",
            "properties": {
                "complete": {
                    "type": "boolean",
                    "description": "True only if every finding was checked.",
                },
                "results": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "finding": {"type": "string"},
                            "verdict": {
                                "type": "string",
                                "enum": ["CONFIRMED", "REFUTED", "UNKNOWN"],
                            },
                            "boot_critical": {
                                "type": "string",
                                "enum": ["YES", "NO", "UNKNOWN"],
                            },
                            "evidence": {"type": "string"},
                        },
                        "required": [
                            "finding", "verdict", "boot_critical", "evidence"
                        ],
                    },
                },
            },
            "required": ["complete", "results"],
        },
    },
}

PLAN_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "submit_planning_report",
        "description": "Submit the proposed repair plan.",
        "parameters": {
            "type": "object",
            "properties": {
                "complete": {
                    "type": "boolean",
                    "description": (
                        "True if the repair plan covers every confirmed problem "
                        "and is ready for execution."
                    ),
                },
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "step": {"type": "integer"},
                            "action": {"type": "string"},
                            "evidence": {"type": "string"},
                        },
                        "required": ["step", "action", "evidence"],
                    },
                },
            },
            "required": ["complete", "steps"],
        },
    },
}

REPAIR_REPORT_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "submit_repair_report",
        "description": "Submit the final repair execution report.",
        "parameters": {
            "type": "object",
            "properties": {
                "repaired": {
                    "type": "boolean",
                    "description": (
                        "True if you believe the reported problem was repaired, "
                        "otherwise false."
                    ),
                },
                "summary": {
                    "type": "string",
                    "description": (
                        "Describe what was done, any adaptations or failures, "
                        "and the final observed system state."
                    ),
                },
            },
            "required": ["repaired", "summary"],
        },
    },
}
