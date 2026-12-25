"""Central registry exporting all 40 SQLAlchemy models for LegalLens PK."""
from __future__ import annotations

from app.models.administration import (
    AuditLog,
    EvaluationQuestion,
    EvaluationResult,
    IngestionLog,
    SystemSetting,
)
from app.models.ai_retrieval import (
    EmbeddingRecord,
    LegalChunk,
    RetrievalLog,
    SearchIndex,
    SourceReference,
)
from app.models.authentication import (
    LoginActivity,
    Permission,
    Role,
    User,
    UserRole,
    role_permissions,
)
from app.models.chat import (
    AIResponse,
    AnswerCitation,
    AnswerFeedback,
    ChatMessage,
    ChatSession,
)
from app.models.legal_documents import (
    DocumentVersion,
    LegalAct,
    LegalChapter,
    LegalSection,
    LegalSubsection,
)
from app.models.legal_taxonomy import (
    ActCategory,
    Jurisdiction,
    LegalCategory,
    LegalCollection,
    LegalKeyword,
    collection_acts,
)
from app.models.research import (
    Bookmark,
    ResearchFolder,
    ResearchNote,
    ResearchTag,
    SavedResearch,
    saved_research_tags,
)
from app.models.uploads import (
    DocumentAccessLog,
    DocumentSummary,
    ExtractedDocumentText,
    ProcessingJob,
    UploadedDocument,
)

ALL_MODELS = [
    # Module A: Authentication & Users (5)
    User,
    Role,
    Permission,
    UserRole,
    LoginActivity,
    # Module B: Legal Documents (5)
    LegalAct,
    DocumentVersion,
    LegalChapter,
    LegalSection,
    LegalSubsection,
    # Module C: AI Knowledge & Retrieval (5)
    LegalChunk,
    EmbeddingRecord,
    SearchIndex,
    RetrievalLog,
    SourceReference,
    # Module D: Chat & AI Research (5)
    ChatSession,
    ChatMessage,
    AIResponse,
    AnswerCitation,
    AnswerFeedback,
    # Module E: Research Workspace (5)
    ResearchFolder,
    SavedResearch,
    Bookmark,
    ResearchNote,
    ResearchTag,
    # Module F: Document Upload & Processing (5)
    UploadedDocument,
    ProcessingJob,
    ExtractedDocumentText,
    DocumentSummary,
    DocumentAccessLog,
    # Module G: Legal Taxonomy & Organization (5)
    LegalCategory,
    Jurisdiction,
    LegalKeyword,
    ActCategory,
    LegalCollection,
    # Module H: Administration & Evaluation (5)
    AuditLog,
    SystemSetting,
    IngestionLog,
    EvaluationQuestion,
    EvaluationResult,
]

__all__ = [
    "ALL_MODELS",
    "role_permissions",
    "saved_research_tags",
    "collection_acts",
    *[m.__name__ for m in ALL_MODELS],
]
