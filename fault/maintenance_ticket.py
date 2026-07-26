import os
import json
from datetime import datetime

class MaintenanceTicket:
    _ticket_counter = 847
    
    def __init__(self):
        self.tickets_dir = r"c:\Honeywell\data\tickets"
        os.makedirs(self.tickets_dir, exist_ok=True)
        
    def generate(self, fault_context: dict, agent_reasoning: str = '', remediation: str = '') -> dict:
        MaintenanceTicket._ticket_counter += 1
        ticket_id = f"WO-{datetime.now().strftime('%Y%m')}-{MaintenanceTicket._ticket_counter:04d}"
        
        severity = fault_context.get('severity', 0.5)
        fault_type = fault_context.get('fault_type', 'unknown')
        
        if fault_type == 'chiller_failure' and severity > 0.7:
            priority = 'CRITICAL'
        elif fault_type in ['chiller_failure', 'stuck_valve']:
            priority = 'HIGH'
        elif fault_type in ['duct_leak', 'sensor_drift'] and severity > 0.3:
            priority = 'MEDIUM'
        else:
            priority = 'LOW'
            
        equipment_map = {
            'PERIMETER_ZN_1': 'AHU-1, VAV-1', 
            'PERIMETER_ZN_2': 'AHU-1, VAV-2', 
            'PERIMETER_ZN_3': 'AHU-2, VAV-3', 
            'PERIMETER_ZN_4': 'AHU-2, VAV-4', 
            'CORE_ZN': 'AHU-3, VAV-5'
        }
        
        zone_id = fault_context.get('zone_id')
        
        ticket = {
            'ticket_id': ticket_id,
            'created_at': datetime.now().isoformat(),
            'priority': priority,
            'fault_type': fault_type,
            'affected_zone': zone_id,
            'equipment': equipment_map.get(zone_id, 'Unknown'),
            'severity_score': severity,
            'estimated_energy_loss_kwh': severity * 3.5,
            'symptom': fault_context.get('symptom', ''),
            'evidence': fault_context.get('evidence', []),
            'recommended_action': fault_context.get('recommended_action', ''),
            'agent_reasoning': agent_reasoning,
            'remediation_applied': remediation,
            'status': 'OPEN'
        }
        
        self.save_ticket(ticket)
        self.generate_pdf(ticket)
        return ticket
        
    def save_ticket(self, ticket: dict) -> str:
        path = os.path.join(self.tickets_dir, f"{ticket['ticket_id']}.json")
        with open(path, 'w') as f:
            json.dump(ticket, f, indent=2)
        return path
        
    def generate_pdf(self, ticket: dict) -> str:
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas
            from reportlab.lib import colors
        except ImportError:
            return None
            
        path = os.path.join(self.tickets_dir, f"{ticket['ticket_id']}.pdf")
        c = canvas.Canvas(path, pagesize=letter)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, 750, "BUILDING MANAGEMENT SYSTEM — MAINTENANCE WORK ORDER")
        
        c.setFont("Helvetica", 12)
        c.drawString(50, 720, f"Ticket ID: {ticket['ticket_id']}")
        c.drawString(50, 700, f"Date: {ticket['created_at']}")
        
        priority_colors = {
            'CRITICAL': colors.red,
            'HIGH': colors.orange,
            'MEDIUM': colors.yellow,
            'LOW': colors.green
        }
        
        c.setFillColor(priority_colors.get(ticket['priority'], colors.black))
        c.drawString(50, 680, f"Priority: {ticket['priority']}")
        c.setFillColor(colors.black)
        
        c.drawString(50, 640, f"Fault: {ticket['fault_type']}")
        c.drawString(50, 620, f"Zone: {ticket['affected_zone']} ({ticket['equipment']})")
        
        c.drawString(50, 580, "AI Reasoning:")
        c.setFont("Helvetica", 10)
        c.drawString(70, 560, ticket['agent_reasoning'][:100] + "..." if len(ticket['agent_reasoning']) > 100 else ticket['agent_reasoning'])
        
        c.setFont("Helvetica", 12)
        c.drawString(50, 520, "Remediation Applied:")
        c.setFont("Helvetica", 10)
        c.drawString(70, 500, ticket['remediation_applied'][:100] + "..." if len(ticket['remediation_applied']) > 100 else ticket['remediation_applied'])
        
        c.save()
        return path
        
    def get_all_tickets(self) -> list:
        tickets = []
        for f in os.listdir(self.tickets_dir):
            if f.endswith('.json'):
                with open(os.path.join(self.tickets_dir, f), 'r') as file:
                    tickets.append(json.load(file))
        return tickets
        
    def get_open_tickets(self) -> list:
        return [t for t in self.get_all_tickets() if t.get('status') == 'OPEN']
        
    def close_ticket(self, ticket_id: str, resolution: str) -> bool:
        path = os.path.join(self.tickets_dir, f"{ticket_id}.json")
        if not os.path.exists(path):
            return False
            
        with open(path, 'r') as f:
            ticket = json.load(f)
            
        ticket['status'] = 'CLOSED'
        ticket['resolution'] = resolution
        ticket['closed_at'] = datetime.now().isoformat()
        
        with open(path, 'w') as f:
            json.dump(ticket, f, indent=2)
        return True
