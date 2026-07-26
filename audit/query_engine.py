from datetime import datetime

CANNED_QUERIES = {
    'faults': "SELECT timestamp, agent, zone_id, reasoning, constraint_applied FROM decisions WHERE constraint_applied LIKE '%fault%' OR reasoning LIKE '%fault%' ORDER BY timestamp DESC LIMIT 5",
    'savings': "SELECT cycle_id, baseline_kwh, optimized_kwh, kwh_saved FROM cycles ORDER BY started_at DESC LIMIT 10",
    'comfort': "SELECT AVG(pmv_avg), MIN(pmv_avg), MAX(pmv_avg) FROM cycles",
    'decisions': "SELECT timestamp, agent, zone_id, decision, reasoning FROM decisions ORDER BY timestamp DESC LIMIT 10",
    'worst zone': "SELECT zone_id, COUNT(*) as violations FROM decisions WHERE constraint_applied IS NOT NULL GROUP BY zone_id ORDER BY violations DESC LIMIT 1",
    'energy': "SELECT SUM(kwh_saved), AVG(kwh_saved) FROM cycles",
    'recent': "SELECT timestamp, agent, decision FROM decisions ORDER BY timestamp DESC LIMIT 5"
}

class AuditQueryEngine:
    def __init__(self, audit_trail, llm_client):
        self.audit_trail = audit_trail
        self.llm_client = llm_client
        self.history = []
        
    def query(self, natural_language_question: str) -> dict:
        nlq_lower = natural_language_question.lower()
        sql = None
        
        for kw, q in CANNED_QUERIES.items():
            if kw in nlq_lower:
                sql = q
                break
                
        if not sql:
            sql = self._nl_to_sql(natural_language_question)
            
        if not self._validate_sql(sql):
            return {
                'question': natural_language_question,
                'sql_query': sql,
                'raw_results': [],
                'answer': 'Query rejected due to security constraints.',
                'timestamp': datetime.now().isoformat()
            }
            
        results = self._execute_query(sql)
        answer = self._results_to_narrative(natural_language_question, results, sql)
        
        res = {
            'question': natural_language_question,
            'sql_query': sql,
            'raw_results': results,
            'answer': answer,
            'timestamp': datetime.now().isoformat()
        }
        self.history.append(res)
        return res
        
    def _nl_to_sql(self, question: str) -> str:
        # Mock LLM generation for hackathon if no real LLM client
        return "SELECT timestamp, agent, decision FROM decisions ORDER BY timestamp DESC LIMIT 5"
        
    def _validate_sql(self, sql: str) -> bool:
        s = sql.strip().upper()
        if not s.startswith('SELECT'):
            return False
        for bad in ['DROP', 'INSERT', 'UPDATE', 'DELETE', 'ALTER']:
            if bad in s:
                return False
        return True
        
    def _results_to_narrative(self, question: str, results: list, sql: str) -> str:
        # Mock LLM explanation
        if not results:
            return "I couldn't find any data answering that question."
        return f"Based on the data, here is the answer: Found {len(results)} records."
        
    def _execute_query(self, sql: str) -> list[dict]:
        with self.audit_trail._lock:
            c = self.audit_trail.conn.cursor()
            try:
                c.execute(sql)
                return [dict(row) for row in c.fetchall()]
            except Exception:
                return []
                
    def get_query_history(self) -> list:
        return self.history
