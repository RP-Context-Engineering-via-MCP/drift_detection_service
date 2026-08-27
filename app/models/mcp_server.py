from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum
import uuid

class MCPDriftSeverity(str, Enum):
    HEALTHY = "HEALTHY"             # 0 - 20
    REVIEW = "REVIEW"               # 21 - 40
    ELEVATED_RISK = "ELEVATED_RISK" # 41 - 60
    IMMEDIATE_INVESTIGATION = "IMMEDIATE_INVESTIGATION" # 61+

class MCPDriftType(str, Enum):
    CONFIG_CHANGE = "CONFIG_CHANGE"
    PERMISSION_CHANGE = "PERMISSION_CHANGE"
    TOOL_CHANGE = "TOOL_CHANGE"
    USAGE_ANOMALY = "USAGE_ANOMALY"
    SECURITY_FINDING = "SECURITY_FINDING"
    OWNERSHIP_ISSUE = "OWNERSHIP_ISSUE"

@dataclass
class MCPTool:
    name: str
    description: str = ""
    input_schema: Dict[str, Any] = field(default_factory=dict)
    output_schema: Dict[str, Any] = field(default_factory=dict)
    required_permissions: List[str] = field(default_factory=list)

@dataclass
class MCPOwnership:
    original_approver: Optional[str] = None
    current_owners: List[str] = field(default_factory=list)
    last_review_date: Optional[str] = None # ISO format date
    business_justification: Optional[str] = None
    data_classification: Optional[str] = None

@dataclass
class MCPServerConfig:
    server_name: str
    url: str
    auth_type: str
    tools: List[MCPTool] = field(default_factory=list)
    oauth_scopes: List[str] = field(default_factory=list)
    graph_permissions: List[str] = field(default_factory=list)
    service_principals: List[str] = field(default_factory=list)
    network_restrictions: List[str] = field(default_factory=list)
    rate_limits: Dict[str, Any] = field(default_factory=dict)
    ownership: Optional[MCPOwnership] = None

@dataclass
class MCPTelemetry:
    executions_per_day: int = 0
    average_latency_ms: float = 0.0
    error_rate: float = 0.0
    unique_users: int = 0
    geographic_regions: List[str] = field(default_factory=list)

@dataclass
class MCPStateSnapshot:
    """Represents a point-in-time state of an MCP server."""
    snapshot_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    server_id: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    config: MCPServerConfig = None
    telemetry: Optional[MCPTelemetry] = None

@dataclass
class MCPDriftFinding:
    server_name: str
    severity: MCPDriftSeverity
    drift_type: MCPDriftType
    change_description: str
    score_impact: int
    details: Dict[str, Any] = field(default_factory=dict)

@dataclass
class MCPDriftReport:
    server_name: str
    total_score: int
    status: MCPDriftSeverity
    findings: List[MCPDriftFinding] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def calculate_status(self):
        if self.total_score <= 20:
            self.status = MCPDriftSeverity.HEALTHY
        elif self.total_score <= 40:
            self.status = MCPDriftSeverity.REVIEW
        elif self.total_score <= 60:
            self.status = MCPDriftSeverity.ELEVATED_RISK
        else:
            self.status = MCPDriftSeverity.IMMEDIATE_INVESTIGATION
