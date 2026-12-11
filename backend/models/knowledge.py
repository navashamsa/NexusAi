from pydantic import BaseModel, Field


class KnowledgeDocument(BaseModel):
    document_id: str
    title: str
    content: str
    source: str
    metadata: dict = Field(default_factory=dict)


class KnowledgeSearchResult(BaseModel):
    document_id: str
    title: str
    source: str
    snippet: str
    score: float = Field(ge=0.0)
    metadata: dict = Field(default_factory=dict)
