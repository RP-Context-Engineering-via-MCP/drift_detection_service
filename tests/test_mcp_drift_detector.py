import pytest
from datetime import datetime, timedelta
from app.models.mcp_server import (
    MCPServerConfig,
    MCPTool,
    MCPOwnership,
    MCPTelemetry,
    MCPStateSnapshot,
    MCPDriftSeverity,
    MCPDriftType
)
from app.detectors.mcp_drift_detector import MCPDriftDetector

@pytest.fixture
def baseline_snapshot():
    return MCPStateSnapshot(
        server_id="server-1",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=[MCPTool(name="GetAccounts"), MCPTool(name="GetContacts")],
            oauth_scopes=["Accounts.Read"],
            ownership=MCPOwnership(
                original_approver="admin@company.com",
                current_owners=["owner1@company.com"],
                last_review_date=datetime.utcnow().isoformat(),
                business_justification="Sales team integration"
            )
        ),
        telemetry=MCPTelemetry(
            executions_per_day=50,
            average_latency_ms=120.5,
            error_rate=0.01
        )
    )

def test_no_drift(baseline_snapshot):
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, baseline_snapshot)
    assert report.total_score == 0
    assert report.status == MCPDriftSeverity.HEALTHY
    assert len(report.findings) == 0

def test_config_drift(baseline_snapshot):
    current = MCPStateSnapshot(
        server_id="server-1",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp-new.company.com", # Changed URL
            auth_type="BasicAuth", # Changed Auth
            tools=[MCPTool(name="GetAccounts"), MCPTool(name="GetContacts")],
            oauth_scopes=["Accounts.Read"],
            ownership=baseline_snapshot.config.ownership
        ),
        telemetry=baseline_snapshot.telemetry
    )
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, current)
    
    assert report.total_score == 70  # URL_CHANGE(30) + AUTH_CHANGE(40)
    assert report.status == MCPDriftSeverity.IMMEDIATE_INVESTIGATION
    
    finding_types = [f.drift_type for f in report.findings]
    assert MCPDriftType.CONFIG_CHANGE in finding_types

def test_permission_drift(baseline_snapshot):
    current = MCPStateSnapshot(
        server_id="server-1",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=[MCPTool(name="GetAccounts"), MCPTool(name="GetContacts")],
            oauth_scopes=["Accounts.Read", "Mail.ReadWrite"], # Added scope
            ownership=baseline_snapshot.config.ownership
        ),
        telemetry=baseline_snapshot.telemetry
    )
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, current)
    
    assert report.total_score == 40
    assert report.status == MCPDriftSeverity.REVIEW
    assert any("Mail.ReadWrite" in f.change_description for f in report.findings)

def test_tool_drift(baseline_snapshot):
    current = MCPStateSnapshot(
        server_id="server-1",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=[MCPTool(name="GetAccounts"), MCPTool(name="DeleteCustomer")], # Added one, removed one
            oauth_scopes=["Accounts.Read"],
            ownership=baseline_snapshot.config.ownership
        ),
        telemetry=baseline_snapshot.telemetry
    )
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, current)
    
    assert report.total_score == 35 # NEW_TOOL(30) + METADATA_CHANGE(5)
    assert report.status == MCPDriftSeverity.REVIEW

def test_behavioral_drift(baseline_snapshot):
    current = MCPStateSnapshot(
        server_id="server-1",
        config=baseline_snapshot.config,
        telemetry=MCPTelemetry(
            executions_per_day=5500, # 100x spike
            average_latency_ms=120.5,
            error_rate=0.01
        )
    )
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, current)
    
    assert report.total_score == 30 # USAGE_ANOMALY(15) * 2
    assert report.status == MCPDriftSeverity.REVIEW

def test_ownership_drift(baseline_snapshot):
    old_date = (datetime.utcnow() - timedelta(days=200)).isoformat()
    current = MCPStateSnapshot(
        server_id="server-1",
        config=MCPServerConfig(
            server_name="Salesforce-MCP",
            url="https://mcp.company.com",
            auth_type="OAuth",
            tools=baseline_snapshot.config.tools,
            oauth_scopes=["Accounts.Read"],
            ownership=MCPOwnership(
                original_approver="admin@company.com",
                current_owners=[], # No owners
                last_review_date=old_date, # Too old
                business_justification=None # No justification
            )
        ),
        telemetry=baseline_snapshot.telemetry
    )
    detector = MCPDriftDetector()
    report = detector.detect_drift(baseline_snapshot, current)
    
    # Missing owner (20) + Old review (20) + No justification (5)
    assert report.total_score == 45
    assert report.status == MCPDriftSeverity.ELEVATED_RISK
