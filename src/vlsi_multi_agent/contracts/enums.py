from enum import Enum


class Caller(str, Enum):
    ENGINEER = "engineer"
    API = "api"
    VLSI_FLOW_ORCHESTRATOR = "vlsi-flow-orchestrator"


class ExecutionMode(str, Enum):
    STANDALONE = "standalone"
    ORCHESTRATED = "orchestrated"


class RequestedOutcome(str, Enum):
    INVESTIGATION = "investigation"
    PREFLIGHT = "preflight"
    REVALIDATION = "revalidation"
    PACKAGE = "package"


class Permission(str, Enum):
    READ = "read"
    SUBMIT_JOB = "submit_job"
    MUTATE_DESIGN = "mutate_design"


class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class ResultStatus(str, Enum):
    COMPLETED = "completed"
    NEEDS_APPROVAL = "needs_approval"
    BLOCKED = "blocked"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
