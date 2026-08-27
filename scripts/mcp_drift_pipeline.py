#!/usr/bin/env python
import json
import logging
from datetime import datetime, timedelta
from app.models.mcp_server import (
    MCPServerConfig, MCPTool, MCPOwnership, MCPTelemetry, 
    MCPStateSnapshot, MCPDriftSeverity
)
from app.detectors.mcp_drift_detector import MCPDriftDetector

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def get_baseline() -> MCPStateSnapshot:
    """Mock fetching approved baseline from Dataverse / Table Storage."""
    return MCPStateSnapshot(
        server_id="mcp-001",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=[
                MCPTool(name="GetAccounts"), 
                MCPTool(name="GetContacts")
            ],
            oauth_scopes=["Accounts.Read"],
            ownership=MCPOwnership(
                original_approver="admin@company.com",
                current_owners=["owner1@company.com"],
                last_review_date=datetime.utcnow().isoformat(),
                business_justification="Sales CRM access"
            )
        ),
        telemetry=MCPTelemetry(
            executions_per_day=50,
            error_rate=0.01
        )
    )

def collect_current_state() -> MCPStateSnapshot:
    """Mock running a scheduled collector job (Logic App, Function, etc)."""
    # Create some drift intentionally
    return MCPStateSnapshot(
        server_id="mcp-001",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=[
                MCPTool(name="GetAccounts"), 
                MCPTool(name="GetContacts"),
                MCPTool(name="DeleteCustomer") # Added tool
            ],
            oauth_scopes=["Accounts.Read", "Data.Export"], # Added scope
            ownership=MCPOwnership(
                original_approver="admin@company.com",
                current_owners=[], # Missing owner
                last_review_date=(datetime.utcnow() - timedelta(days=200)).isoformat(), # Stale
                business_justification="Sales CRM access"
            )
        ),
        telemetry=MCPTelemetry(
            executions_per_day=150, # Slight usage increase, not anomalous
            error_rate=0.01
        )
    )

def main():
    logging.info("Starting MCP Drift Detection Pipeline...")
    
    # 1. Baseline
    logging.info("Step 1: Capturing baseline configuration.")
    baseline = get_baseline()
    
    # 2. Collect
    logging.info("Step 2: Collecting current MCP server state.")
    current_state = collect_current_state()
    
    # 3. Compare & Score
    logging.info("Step 3 & 4: Comparing state and calculating risk score.")
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline, current_state)
    
    # 4. Report
    logging.info("Step 5: Generating Report.")
    
    print("\n" + "="*50)
    print("MCP DRIFT REPORT")
    print("="*50)
    print(f"Server: {report.server_name}")
    print(f"Status: {report.status.value}")
    print(f"Drift Score: {report.total_score}")
    print(f"Timestamp: {report.timestamp}")
    print("\nFindings:")
    
    for i, finding in enumerate(report.findings, 1):
        print(f"  {i}. [{finding.severity.value}] {finding.drift_type.value} (+{finding.score_impact})")
        print(f"     {finding.change_description}")
        
    print("="*50 + "\n")
    
    if report.status in [MCPDriftSeverity.ELEVATED_RISK, MCPDriftSeverity.IMMEDIATE_INVESTIGATION]:
        logging.warning("High risk drift detected! Triggering Sentinel alert / investigation ticket.")

if __name__ == "__main__":
    main()
