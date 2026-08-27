from typing import List, Dict, Any, Tuple
from datetime import datetime, timedelta
from app.models.mcp_server import (
    MCPStateSnapshot, MCPDriftReport, MCPDriftFinding,
    MCPDriftType, MCPDriftSeverity
)

class MCPDriftDetector:
    """
    Detects drift in MCP servers by comparing a baseline snapshot 
    against a current snapshot.
    """
    
    def __init__(self):
        # Base weights as proposed
        self.weights = {
            "NEW_OAUTH_SCOPE": 40,
            "AUTH_CHANGE": 40,
            "NEW_TOOL": 30,
            "URL_CHANGE": 30,
            "OWNER_MISSING": 20,
            "METADATA_CHANGE": 5,
            "USAGE_ANOMALY": 15,
            "SECURITY_FINDING": 10,
        }

    def detect_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> MCPDriftReport:
        if not baseline or not current:
            raise ValueError("Both baseline and current snapshots are required.")
            
        server_name = current.config.server_name
        findings: List[MCPDriftFinding] = []
        
        # 1. Configuration Drift
        findings.extend(self._check_config_drift(baseline, current))
        
        # 2. Permission Drift
        findings.extend(self._check_permission_drift(baseline, current))
        
        # 3. Tool Drift
        findings.extend(self._check_tool_drift(baseline, current))
        
        # 4. Behavioral Drift
        findings.extend(self._check_behavioral_drift(baseline, current))
        
        # 6. Ownership Drift
        findings.extend(self._check_ownership_drift(baseline, current))
        
        # Calculate total score
        total_score = sum(finding.score_impact for finding in findings)
        
        report = MCPDriftReport(
            server_name=server_name,
            total_score=total_score,
            status=MCPDriftSeverity.HEALTHY, # Will be recalculated
            findings=findings
        )
        report.calculate_status()
        return report
        
    def _check_config_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> List[MCPDriftFinding]:
        findings = []
        server_name = current.config.server_name
        
        if baseline.config.url != current.config.url:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.ELEVATED_RISK,
                drift_type=MCPDriftType.CONFIG_CHANGE,
                change_description=f"Endpoint URL changed from {baseline.config.url} to {current.config.url}",
                score_impact=self.weights["URL_CHANGE"]
            ))
            
        if baseline.config.auth_type != current.config.auth_type:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.IMMEDIATE_INVESTIGATION,
                drift_type=MCPDriftType.CONFIG_CHANGE,
                change_description=f"Authentication mode changed from {baseline.config.auth_type} to {current.config.auth_type}",
                score_impact=self.weights["AUTH_CHANGE"]
            ))
            
        return findings

    def _check_permission_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> List[MCPDriftFinding]:
        findings = []
        server_name = current.config.server_name
        
        # Check OAuth Scopes
        baseline_scopes = set(baseline.config.oauth_scopes)
        current_scopes = set(current.config.oauth_scopes)
        
        new_scopes = current_scopes - baseline_scopes
        if new_scopes:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.IMMEDIATE_INVESTIGATION,
                drift_type=MCPDriftType.PERMISSION_CHANGE,
                change_description=f"New OAuth scopes added: {', '.join(new_scopes)}",
                score_impact=self.weights["NEW_OAUTH_SCOPE"]
            ))
            
        # Check Graph Permissions
        baseline_graph = set(baseline.config.graph_permissions)
        current_graph = set(current.config.graph_permissions)
        new_graph = current_graph - baseline_graph
        if new_graph:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.IMMEDIATE_INVESTIGATION,
                drift_type=MCPDriftType.PERMISSION_CHANGE,
                change_description=f"New Graph permissions granted: {', '.join(new_graph)}",
                score_impact=self.weights["NEW_OAUTH_SCOPE"] # Treating similar to OAuth
            ))
            
        # Check Service Principals
        baseline_sp = set(baseline.config.service_principals)
        current_sp = set(current.config.service_principals)
        new_sp = current_sp - baseline_sp
        if new_sp:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.ELEVATED_RISK,
                drift_type=MCPDriftType.PERMISSION_CHANGE,
                change_description=f"New service principals configured: {', '.join(new_sp)}",
                score_impact=self.weights["AUTH_CHANGE"] // 2
            ))
            
        return findings

    def _check_tool_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> List[MCPDriftFinding]:
        findings = []
        server_name = current.config.server_name
        
        baseline_tool_names = {t.name for t in baseline.config.tools}
        current_tool_names = {t.name for t in current.config.tools}
        
        added_tools = current_tool_names - baseline_tool_names
        removed_tools = baseline_tool_names - current_tool_names
        
        if added_tools:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.ELEVATED_RISK,
                drift_type=MCPDriftType.TOOL_CHANGE,
                change_description=f"New tools added: {', '.join(added_tools)}",
                score_impact=self.weights["NEW_TOOL"]
            ))
            
        if removed_tools:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.REVIEW,
                drift_type=MCPDriftType.TOOL_CHANGE,
                change_description=f"Tools removed: {', '.join(removed_tools)}",
                score_impact=self.weights["METADATA_CHANGE"]
            ))
            
        return findings

    def _check_behavioral_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> List[MCPDriftFinding]:
        findings = []
        if not baseline.telemetry or not current.telemetry:
            return findings
            
        server_name = current.config.server_name
        
        # 10x usage spike
        if baseline.telemetry.executions_per_day > 0:
            if current.telemetry.executions_per_day >= baseline.telemetry.executions_per_day * 10:
                findings.append(MCPDriftFinding(
                    server_name=server_name,
                    severity=MCPDriftSeverity.IMMEDIATE_INVESTIGATION,
                    drift_type=MCPDriftType.USAGE_ANOMALY,
                    change_description=f"10x Usage spike: went from {baseline.telemetry.executions_per_day} to {current.telemetry.executions_per_day} executions/day",
                    score_impact=self.weights["USAGE_ANOMALY"] * 2
                ))
                
        # Error rate spike (e.g. over 20% increase)
        if current.telemetry.error_rate - baseline.telemetry.error_rate > 0.2:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.ELEVATED_RISK,
                drift_type=MCPDriftType.USAGE_ANOMALY,
                change_description=f"Error rate spiked by {(current.telemetry.error_rate - baseline.telemetry.error_rate)*100:.1f}%",
                score_impact=self.weights["USAGE_ANOMALY"]
            ))

        return findings

    def _check_ownership_drift(self, baseline: MCPStateSnapshot, current: MCPStateSnapshot) -> List[MCPDriftFinding]:
        findings = []
        server_name = current.config.server_name
        
        if not current.config.ownership:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.REVIEW,
                drift_type=MCPDriftType.OWNERSHIP_ISSUE,
                change_description="Ownership record is missing entirely",
                score_impact=self.weights["OWNER_MISSING"]
            ))
            return findings
            
        current_own = current.config.ownership
        
        if not current_own.current_owners:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.ELEVATED_RISK,
                drift_type=MCPDriftType.OWNERSHIP_ISSUE,
                change_description="No current owners assigned to MCP server",
                score_impact=self.weights["OWNER_MISSING"]
            ))
            
        if current_own.last_review_date:
            try:
                # Basic ISO format check
                last_review = datetime.fromisoformat(current_own.last_review_date.replace('Z', '+00:00'))
                if (datetime.utcnow().replace(tzinfo=last_review.tzinfo) - last_review) > timedelta(days=180):
                    findings.append(MCPDriftFinding(
                        server_name=server_name,
                        severity=MCPDriftSeverity.REVIEW,
                        drift_type=MCPDriftType.OWNERSHIP_ISSUE,
                        change_description="No ownership review in over 180 days",
                        score_impact=self.weights["OWNER_MISSING"]
                    ))
            except ValueError:
                pass # Ignore parsing errors for now
                
        if not current_own.business_justification:
            findings.append(MCPDriftFinding(
                server_name=server_name,
                severity=MCPDriftSeverity.REVIEW,
                drift_type=MCPDriftType.OWNERSHIP_ISSUE,
                change_description="No business sponsor/justification provided",
                score_impact=self.weights["METADATA_CHANGE"]
            ))
            
        return findings
