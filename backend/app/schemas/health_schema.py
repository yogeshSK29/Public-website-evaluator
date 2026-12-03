from pydantic import BaseModel
from typing import Dict, Any


class HealthResponse(BaseModel):
    status: str
    project: str
    version: str
    environment: str
    database_connected: bool
    details: Dict[str, Any]
