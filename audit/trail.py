import sqlite3
import json
import os
import threading
from datetime import datetime

class AuditTrail:
    def __init__(self, db_path: str = None):
        if db_path is None:
            self.db_path = r"c:\Honeywell\data\audit_trail.db"
        else:
            self.db_path = db_path
            
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    cycle_id TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    zone_id TEXT,
                    input_data TEXT,
                    reasoning TEXT,
                    decision TEXT,
                    constraint_applied TEXT,
                    outcome TEXT,
                    energy_impact_kwh REAL DEFAULT 0
                )
                """)
                c.execute("""
                CREATE TABLE IF NOT EXISTS cycles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT UNIQUE NOT NULL,
                    started_at DATETIME,
                    completed_at DATETIME,
                    baseline_kwh REAL DEFAULT 0,
                    optimized_kwh REAL DEFAULT 0,
                    kwh_saved REAL DEFAULT 0,
                    fault_detected INTEGER DEFAULT 0,
                    pmv_avg REAL DEFAULT 0
                )
                """)
                conn.commit()

    def _safe_json(self, val):
        if val is None:
            return None
        if isinstance(val, str):
            return val
        try:
            return json.dumps(val, default=str)
        except Exception:
            return str(val)

    def log_decision(self, cycle_id, agent, zone_id, input_data, reasoning, decision, constraint_applied=None, energy_impact_kwh: float = 0) -> int:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                str_zone = str(zone_id) if zone_id is not None else None
                str_input = self._safe_json(input_data)
                str_reasoning = str(reasoning) if reasoning is not None else ''
                str_decision = self._safe_json(decision)
                str_constraint = str(constraint_applied) if constraint_applied is not None else None

                c.execute("""
                    INSERT INTO decisions (cycle_id, agent, zone_id, input_data, reasoning, decision, constraint_applied, energy_impact_kwh)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(cycle_id), 
                    str(agent), 
                    str_zone, 
                    str_input, 
                    str_reasoning, 
                    str_decision, 
                    str_constraint, 
                    float(energy_impact_kwh or 0)
                ))
                conn.commit()
                return c.lastrowid
            
    def update_outcome(self, cycle_id: str, outcome: dict):
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("UPDATE decisions SET outcome=? WHERE cycle_id=?", (json.dumps(outcome), cycle_id))
                conn.commit()
            
    def log_cycle(self, cycle_id: str, baseline_kwh: float, optimized_kwh: float, pmv_avg: float, fault_detected: bool = False):
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                kwh_saved = baseline_kwh - optimized_kwh
                now = datetime.now().isoformat()
                
                c.execute("SELECT id FROM cycles WHERE cycle_id=?", (cycle_id,))
                exists = c.fetchone()
                
                if exists:
                    c.execute("""
                        UPDATE cycles 
                        SET completed_at=?, baseline_kwh=?, optimized_kwh=?, kwh_saved=?, fault_detected=?, pmv_avg=?
                        WHERE cycle_id=?
                    """, (now, baseline_kwh, optimized_kwh, kwh_saved, int(fault_detected), pmv_avg, cycle_id))
                else:
                    c.execute("""
                        INSERT INTO cycles (cycle_id, started_at, completed_at, baseline_kwh, optimized_kwh, kwh_saved, fault_detected, pmv_avg)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (cycle_id, now, now, baseline_kwh, optimized_kwh, kwh_saved, int(fault_detected), pmv_avg))
                    
                conn.commit()
            
    def _parse_row(self, row):
        d = dict(row)
        for field in ['input_data', 'decision', 'outcome']:
            if d.get(field):
                try:
                    d[field] = json.loads(d[field])
                except Exception:
                    pass
        return d
        
    def get_decisions(self, last_n: int = 10) -> list[dict]:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT * FROM decisions ORDER BY timestamp DESC LIMIT ?", (last_n,))
                return [self._parse_row(row) for row in c.fetchall()]
            
    def get_cycle_history(self, last_n: int = 20) -> list[dict]:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT * FROM cycles ORDER BY started_at DESC LIMIT ?", (last_n,))
                return [dict(row) for row in c.fetchall()]
            
    def get_decisions_by_agent(self, agent: str, last_n: int = 20) -> list[dict]:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT * FROM decisions WHERE agent=? ORDER BY timestamp DESC LIMIT ?", (agent, last_n))
                return [self._parse_row(row) for row in c.fetchall()]
            
    def search_decisions(self, query: str) -> list[dict]:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                search = f"%{query}%"
                c.execute("SELECT * FROM decisions WHERE reasoning LIKE ? OR decision LIKE ? ORDER BY timestamp DESC", (search, search))
                return [self._parse_row(row) for row in c.fetchall()]
            
    def get_fault_history(self) -> list[dict]:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT * FROM decisions WHERE constraint_applied LIKE '%fault%' OR reasoning LIKE '%fault%' ORDER BY timestamp DESC")
                return [self._parse_row(row) for row in c.fetchall()]
            
    def get_stats(self) -> dict:
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM decisions")
                total_decisions = c.fetchone()[0]
                
                c.execute("SELECT COUNT(*), SUM(kwh_saved), AVG(pmv_avg) FROM cycles")
                res = c.fetchone()
                
                return {
                    'total_decisions': total_decisions,
                    'total_cycles': res[0] or 0,
                    'total_kwh_saved': res[1] or 0,
                    'avg_pmv': res[2] or 0
                }
            
    def get_entry_count(self) -> int:
        """Return total count of decision entries."""
        with self._lock:
            with self._get_conn() as conn:
                c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM decisions")
                return c.fetchone()[0]

    def close(self):
        pass
