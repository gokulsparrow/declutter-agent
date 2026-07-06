from typing import Optional
from datetime import datetime
from sqlmodel import Field, SQLModel

class Scan(SQLModel, table=True):
    __tablename__ = "scans"
    id: Optional[int] = Field(default=None, primary_key=True)
    path: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    total_files: Optional[int] = None
    total_size_bytes: Optional[int] = None

class FileInventory(SQLModel, table=True):
    __tablename__ = "file_inventory"
    id: Optional[int] = Field(default=None, primary_key=True)
    scan_id: int
    path: str
    size: int
    mime_type: str
    created_at: float
    modified_at: float
    accessed_at: float
    sha256: Optional[str] = None
    phash: Optional[str] = None

class DuplicateGroup(SQLModel, table=True):
    __tablename__ = "duplicate_groups"
    id: Optional[int] = Field(default=None, primary_key=True)
    scan_id: int
    group_type: str # 'exact' or 'near'
    file_ids: str # JSON list of FileInventory.id
    est_savings_bytes: int

class Classification(SQLModel, table=True):
    __tablename__ = "classifications"
    id: Optional[int] = Field(default=None, primary_key=True)
    file_id: int
    verdict: str # 'keep', 'review', 'likely-delete'
    rationale: str
    confidence: float

class ActionPlan(SQLModel, table=True):
    __tablename__ = "action_plan"
    id: Optional[int] = Field(default=None, primary_key=True)
    scan_id: int
    plan_json: str
    total_est_savings_bytes: int
    status: str # 'proposed', 'approved', 'partial', 'rejected'

class AgentAction(SQLModel, table=True):
    __tablename__ = "agent_actions"
    id: Optional[int] = Field(default=None, primary_key=True)
    action_type: str
    file_id: int
    before_state: str
    after_state: str
    timestamp: datetime
    undoable: bool

class Quarantine(SQLModel, table=True):
    __tablename__ = "quarantine"
    id: Optional[int] = Field(default=None, primary_key=True)
    original_path: str
    quarantine_path: str
    quarantined_at: datetime
    purge_at: datetime

class UserPreference(SQLModel, table=True):
    __tablename__ = "user_preferences"
    id: Optional[int] = Field(default=None, primary_key=True)
    pattern: str
    decision: str
    learned_from_scan_id: int
