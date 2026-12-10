"""Database schema and initialization for WEFT Dashboard."""

import sqlite3, os

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT, version TEXT,
    status TEXT DEFAULT 'planned', skills TEXT, permissions TEXT,
    safety_boundary TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL REFERENCES agents(id),
    task_id TEXT, execution_mode TEXT DEFAULT 'standalone', status TEXT,
    verdict TEXT, confidence REAL, runtime_ms INTEGER, input_mode TEXT,
    manifest_baseline TEXT, manifest_candidate TEXT, result_json TEXT,
    error_message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL REFERENCES runs(id),
    finding_id TEXT, severity TEXT, domain TEXT, description TEXT, metric TEXT,
    baseline_value REAL, candidate_value REAL, delta REAL, confidence REAL,
    root_cause_hypothesis TEXT, owner TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT, finding_id INTEGER NOT NULL REFERENCES findings(id),
    artifact TEXT, content_hash TEXT, description TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL REFERENCES runs(id),
    action TEXT NOT NULL, owner TEXT, priority TEXT, resolved INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL REFERENCES agents(id),
    total_runs INTEGER DEFAULT 0, success_rate REAL DEFAULT 0.0,
    avg_runtime_ms REAL DEFAULT 0.0, total_findings INTEGER DEFAULT 0,
    last_run_at TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_runs_agent ON runs(agent_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id);
CREATE INDEX IF NOT EXISTS idx_findings_severity ON findings(severity);
CREATE INDEX IF NOT EXISTS idx_evidence_finding ON evidence(finding_id);
CREATE INDEX IF NOT EXISTS idx_actions_run ON actions(run_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_metrics_agent ON metrics(agent_id);

-- Mission orchestration tables
CREATE TABLE IF NOT EXISTS missions (
    mission_id TEXT PRIMARY KEY,
    objective TEXT,
    status TEXT DEFAULT 'created',
    confidence REAL DEFAULT 0.0,
    summary TEXT,
    error_message TEXT,
    tasks_json TEXT DEFAULT '[]',
    evidence_json TEXT DEFAULT '{}',
    worker_count INTEGER DEFAULT 0,
    total_findings INTEGER DEFAULT 0,
    created_at TEXT,
    updated_at TEXT,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS mission_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id TEXT NOT NULL REFERENCES missions(mission_id),
    event_type TEXT NOT NULL,
    event_data TEXT DEFAULT '{}',
    timestamp TEXT
);
CREATE INDEX IF NOT EXISTS idx_mission_events_id ON mission_events(mission_id, timestamp);
"""

_DEFAULT_DB = os.environ.get("WEFT_DB_PATH",
    os.path.join(os.path.dirname(__file__), "..", "data", "dashboard.db"))


def get_connection(db_path=None):
    conn = sqlite3.connect(str(db_path or _DEFAULT_DB))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database(conn):
    for stmt in SCHEMA_SQL.split(";"):
        s = stmt.strip()
        if s:
            conn.execute(s + ";")
    conn.commit()


def seed_initial_agents(conn):
    agents = [
        {"id": "synthesis-regression-agent", "name": "Synthesis Regression Agent",
         "description": "Compare synthesis QoR between revisions, attribute regressions, recommend experiments.",
         "version": "1.0.0", "status": "active",
         "skills": '["manifest-preflight","synthesis-log-normalizer","qor-delta-analysis","hierarchical-regression-attribution","bounded-experiment-planning"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Originals read-only; sandbox execution per autonomy envelope. Must not declare QoR acceptable, rewrite RTL, or waive warnings."},
        {"id": "constraint-intent-agent", "name": "Constraint Intent Agent",
         "description": "SDC semantics, exception coverage, and block/top consistency.",
         "version": "1.0.0", "status": "active",
         "skills": '["sdc-object-resolution","semantic-constraint-diff","exception-coverage-analysis","block-top-intent-correlation","constraint-review-packet"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must never invent, broaden, or approve false paths, multicycle paths, clock relationships, or case analysis."},
        {"id": "lec-triage-agent", "name": "LEC Triage Agent",
         "description": "Equivalence setup validation and proof-failure classification.",
         "version": "1.0.0", "status": "active",
         "skills": '["lec-setup-preflight","compare-point-clustering","transformation-trace","counterexample-evidence-extraction","formal-assumption-governance"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Cannot silently add assumptions, cut points, or black boxes."},
        {"id": "dft-handoff-agent", "name": "DFT Handoff Agent",
         "description": "DFT intent consistency across RTL, insertion, synthesis, LEC, and ATPG.",
         "version": "1.0.0", "status": "active",
         "skills": '["dft-spec-consistency","clock-reset-testmode-audit","dft-drc-clustering","scan-handoff-impact-analysis","atpg-readiness-check"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not choose compression architecture, insert test points, waive coverage, or accept DFT results."},
        {"id": "pnr-mission-control", "name": "PnR Mission Control",
         "description": "Floorplan, placement, congestion, CTS, routing, and run operations.",
         "version": "1.0.0", "status": "active",
         "skills": '["pnr-run-manifest","floorplan-comparison","congestion-attribution","cts-regression-analysis","route-correlation","job-monitor-and-recovery","qor-timeseries"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not launch expensive jobs, consume scarce licenses, kill jobs, mutate layout, or overwrite checkpoints without approval."},
        {"id": "sta-closure-agent", "name": "STA Closure Agent",
         "description": "MMMC normalization, path clustering, timing attribution, and ownership.",
         "version": "1.0.0", "status": "active",
         "skills": '["sta-report-normalization","mmmc-scenario-audit","path-family-clustering","timing-delta-attribution","block-top-correlation","timing-owner-routing"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not calculate independent slack, remove scenarios, alter signoff constraints, or declare timing closure."},
        {"id": "eco-revalidation-agent", "name": "ECO Revalidation Agent",
         "description": "ECO ledger, blast-radius analysis, and minimum safe rerun planning.",
         "version": "1.0.0", "status": "active",
         "skills": '["eco-ledger","design-object-diff","dependency-impact-analysis","stale-evidence-marking","rerun-matrix-planning","rollback-readiness"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not merge, implement, waive, or approve ECOs."},
        {"id": "physical-verification-agent", "name": "Physical Verification Agent",
         "description": "DRC, LVS, ERC/PERC, antenna, fill, waiver, and deck provenance.",
         "version": "1.0.0", "status": "active",
         "skills": '["pv-manifest-preflight","drc-root-family-clustering","lvs-mismatch-dependency-tree","erc-perc-intent-audit","antenna-fill-impact","waiver-governance","deck-delta-analysis"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not modify layout or decks, accept LVS, waive markers, or declare physical verification clean."},
        {"id": "power-integrity-agent", "name": "Power Integrity & Reliability Agent",
         "description": "Static/dynamic IR, EM, thermal, aging, and multi-voltage coverage.",
         "version": "1.0.0", "status": "active",
         "skills": '["pg-model-preflight","activity-mapping-audit","dynamic-ir-coverage","em-violation-normalization","thermal-model-synchronization","aging-mission-profile","multi-voltage-crossing-coverage"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not invent activity, temperature, package, mission-profile, lifetime, or foundry-limit assumptions."},
        {"id": "signoff-evidence-agent", "name": "Signoff Evidence Agent",
         "description": "Cross-stage baseline consistency, revalidation, and tapeout evidence.",
         "version": "1.0.0", "status": "active",
         "skills": '["signoff-baseline-manifest","cross-stage-evidence-graph","agent-task-routing","approval-and-waiver-audit","revalidation-monitor","tapeout-evidence-packaging"]',
         "permissions": '["read","execute_in_sandbox"]',
         "safety_boundary": "Must not select the tapeout baseline or grant signoff."},
    ]
    # Align legacy dashboard id with the worker_id used by orchestration/ECO.
    try:
        conn.execute("UPDATE agents SET id='power-integrity-agent' WHERE id='power-reliability-agent'")
    except Exception:
        pass
    for a in agents:
        conn.execute("""INSERT OR IGNORE INTO agents (id, name, description, version, status, skills, permissions, safety_boundary)
            VALUES (:id, :name, :description, :version, :status, :skills, :permissions, :safety_boundary)""", a)
    # Converge pre-existing dashboard DBs (rows seeded when agents were planned@0.1.0)
    conn.execute("""UPDATE agents SET version='1.0.0', status='active',
        permissions='["read","execute_in_sandbox"]'
        WHERE id IN (SELECT id FROM agents)""")
    conn.commit()
