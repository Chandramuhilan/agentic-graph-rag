"""
Ontology Versioning Service
Track, version, and manage ontology changes over time
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import json
import difflib
from sqlalchemy import Column, Integer, String, DateTime, JSON, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session
from app.services.database import get_postgres_session

logger = logging.getLogger(__name__)

Base = declarative_base()


class ChangeType(str, Enum):
    """Types of ontology changes"""
    ENTITY_ADDED = "entity_added"
    ENTITY_REMOVED = "entity_removed"
    ENTITY_MODIFIED = "entity_modified"
    RELATION_ADDED = "relation_added"
    RELATION_REMOVED = "relation_removed"
    RELATION_MODIFIED = "relation_modified"
    ATTRIBUTE_ADDED = "attribute_added"
    ATTRIBUTE_REMOVED = "attribute_removed"
    ATTRIBUTE_MODIFIED = "attribute_modified"


class OntologyVersion(Base):
    """Database model for ontology versions"""
    __tablename__ = "ontology_versions"
    
    id = Column(Integer, primary_key=True, index=True)
    version = Column(String, unique=True, index=True)
    parent_version = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String, nullable=True)
    
    # Ontology content
    entities = Column(JSON)  # List of entity definitions
    relations = Column(JSON)  # List of relation definitions
    attributes = Column(JSON)  # Entity attribute definitions
    
    # Change tracking
    changes = Column(JSON)  # List of changes from parent
    change_summary = Column(Text)  # Human-readable summary
    
    # Metadata
    is_active = Column(Integer, default=0)  # Boolean: is this the current version?
    description = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)  # List of tags


class OntologyVersioningService:
    """Service for managing ontology versions"""
    
    def __init__(self, db_session: Optional[Session] = None):
        self.db = db_session
    
    async def create_version(
        self,
        entities: List[Dict[str, Any]],
        relations: List[Dict[str, Any]],
        attributes: Dict[str, Any],
        description: Optional[str] = None,
        created_by: Optional[str] = None,
        parent_version: Optional[str] = None
    ) -> str:
        """
        Create a new ontology version
        
        Args:
            entities: List of entity type definitions
            relations: List of relation type definitions
            attributes: Entity attribute schemas
            description: Version description
            created_by: User who created this version
            parent_version: Parent version ID for diff tracking
            
        Returns:
            Version ID
        """
        # Generate version ID (timestamp-based)
        version_id = f"v{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        
        # Calculate changes from parent if exists
        changes = []
        change_summary = ""
        
        if parent_version:
            parent = await self.get_version(parent_version)
            if parent:
                changes = self._calculate_changes(
                    parent["entities"],
                    entities,
                    parent["relations"],
                    relations,
                    parent["attributes"],
                    attributes
                )
                change_summary = self._generate_change_summary(changes)
        
        # Deactivate previous active version
        if self.db:
            self.db.query(OntologyVersion).filter(
                OntologyVersion.is_active == 1
            ).update({"is_active": 0})
        
        # Create new version
        version = OntologyVersion(
            version=version_id,
            parent_version=parent_version,
            created_by=created_by,
            entities=entities,
            relations=relations,
            attributes=attributes,
            changes=changes,
            change_summary=change_summary,
            is_active=1,
            description=description
        )
        
        if self.db:
            self.db.add(version)
            self.db.commit()
            self.db.refresh(version)
        
        logger.info(f"Created ontology version: {version_id}")
        return version_id
    
    async def get_version(self, version_id: str) -> Optional[Dict[str, Any]]:
        """Get specific ontology version"""
        if not self.db:
            return None
        
        version = self.db.query(OntologyVersion).filter(
            OntologyVersion.version == version_id
        ).first()
        
        if not version:
            return None
        
        return {
            "version": version.version,
            "parent_version": version.parent_version,
            "created_at": version.created_at.isoformat(),
            "created_by": version.created_by,
            "entities": version.entities,
            "relations": version.relations,
            "attributes": version.attributes,
            "changes": version.changes,
            "change_summary": version.change_summary,
            "is_active": bool(version.is_active),
            "description": version.description,
            "tags": version.tags
        }
    
    async def get_active_version(self) -> Optional[Dict[str, Any]]:
        """Get currently active ontology version"""
        if not self.db:
            return None
        
        version = self.db.query(OntologyVersion).filter(
            OntologyVersion.is_active == 1
        ).first()
        
        if not version:
            return None
        
        return await self.get_version(version.version)
    
    async def list_versions(
        self,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """List all ontology versions"""
        if not self.db:
            return []
        
        versions = self.db.query(OntologyVersion).order_by(
            OntologyVersion.created_at.desc()
        ).limit(limit).offset(offset).all()
        
        return [
            {
                "version": v.version,
                "created_at": v.created_at.isoformat(),
                "created_by": v.created_by,
                "is_active": bool(v.is_active),
                "description": v.description,
                "change_count": len(v.changes) if v.changes else 0
            }
            for v in versions
        ]
    
    async def activate_version(self, version_id: str) -> bool:
        """Set a version as active (rollback/rollforward)"""
        if not self.db:
            return False
        
        # Check if version exists
        version = self.db.query(OntologyVersion).filter(
            OntologyVersion.version == version_id
        ).first()
        
        if not version:
            return False
        
        # Deactivate all versions
        self.db.query(OntologyVersion).update({"is_active": 0})
        
        # Activate target version
        version.is_active = 1
        self.db.commit()
        
        logger.info(f"Activated ontology version: {version_id}")
        return True
    
    async def diff_versions(
        self,
        version1_id: str,
        version2_id: str
    ) -> Dict[str, Any]:
        """
        Calculate diff between two versions
        
        Returns:
            Dict with changes and diff visualization
        """
        v1 = await self.get_version(version1_id)
        v2 = await self.get_version(version2_id)
        
        if not v1 or not v2:
            return {"error": "Version not found"}
        
        changes = self._calculate_changes(
            v1["entities"],
            v2["entities"],
            v1["relations"],
            v2["relations"],
            v1["attributes"],
            v2["attributes"]
        )
        
        # Generate unified diff
        diff_text = self._generate_diff_text(v1, v2)
        
        return {
            "version1": version1_id,
            "version2": version2_id,
            "changes": changes,
            "change_summary": self._generate_change_summary(changes),
            "diff_text": diff_text
        }
    
    async def get_version_history(
        self,
        version_id: str
    ) -> List[Dict[str, Any]]:
        """Get full history leading to this version"""
        history = []
        current_id = version_id
        
        while current_id:
            version = await self.get_version(current_id)
            if not version:
                break
            
            history.append({
                "version": version["version"],
                "created_at": version["created_at"],
                "created_by": version["created_by"],
                "description": version["description"],
                "change_count": len(version["changes"])
            })
            
            current_id = version["parent_version"]
        
        return history
    
    def _calculate_changes(
        self,
        old_entities: List[Dict],
        new_entities: List[Dict],
        old_relations: List[Dict],
        new_relations: List[Dict],
        old_attributes: Dict,
        new_attributes: Dict
    ) -> List[Dict[str, Any]]:
        """Calculate changes between two ontology versions"""
        changes = []
        
        # Entity changes
        old_entity_names = {e["name"] for e in old_entities}
        new_entity_names = {e["name"] for e in new_entities}
        
        # Added entities
        for entity in new_entities:
            if entity["name"] not in old_entity_names:
                changes.append({
                    "type": ChangeType.ENTITY_ADDED.value,
                    "entity": entity["name"],
                    "details": entity
                })
        
        # Removed entities
        for entity in old_entities:
            if entity["name"] not in new_entity_names:
                changes.append({
                    "type": ChangeType.ENTITY_REMOVED.value,
                    "entity": entity["name"],
                    "details": entity
                })
        
        # Modified entities
        for new_entity in new_entities:
            old_entity = next(
                (e for e in old_entities if e["name"] == new_entity["name"]),
                None
            )
            if old_entity and old_entity != new_entity:
                changes.append({
                    "type": ChangeType.ENTITY_MODIFIED.value,
                    "entity": new_entity["name"],
                    "old": old_entity,
                    "new": new_entity
                })
        
        # Relation changes (similar logic)
        old_relation_names = {r["name"] for r in old_relations}
        new_relation_names = {r["name"] for r in new_relations}
        
        for relation in new_relations:
            if relation["name"] not in old_relation_names:
                changes.append({
                    "type": ChangeType.RELATION_ADDED.value,
                    "relation": relation["name"],
                    "details": relation
                })
        
        for relation in old_relations:
            if relation["name"] not in new_relation_names:
                changes.append({
                    "type": ChangeType.RELATION_REMOVED.value,
                    "relation": relation["name"],
                    "details": relation
                })
        
        # Attribute changes
        for entity_name in new_attributes.keys():
            if entity_name not in old_attributes:
                changes.append({
                    "type": ChangeType.ATTRIBUTE_ADDED.value,
                    "entity": entity_name,
                    "attributes": new_attributes[entity_name]
                })
            elif old_attributes[entity_name] != new_attributes[entity_name]:
                changes.append({
                    "type": ChangeType.ATTRIBUTE_MODIFIED.value,
                    "entity": entity_name,
                    "old_attributes": old_attributes[entity_name],
                    "new_attributes": new_attributes[entity_name]
                })
        
        for entity_name in old_attributes.keys():
            if entity_name not in new_attributes:
                changes.append({
                    "type": ChangeType.ATTRIBUTE_REMOVED.value,
                    "entity": entity_name,
                    "attributes": old_attributes[entity_name]
                })
        
        return changes
    
    def _generate_change_summary(self, changes: List[Dict[str, Any]]) -> str:
        """Generate human-readable summary of changes"""
        if not changes:
            return "No changes"
        
        summary_parts = []
        
        # Count by type
        change_counts = {}
        for change in changes:
            change_type = change["type"]
            change_counts[change_type] = change_counts.get(change_type, 0) + 1
        
        # Build summary
        for change_type, count in sorted(change_counts.items()):
            type_name = change_type.replace("_", " ").title()
            summary_parts.append(f"{count} {type_name}")
        
        return "; ".join(summary_parts)
    
    def _generate_diff_text(
        self,
        version1: Dict[str, Any],
        version2: Dict[str, Any]
    ) -> str:
        """Generate unified diff text"""
        v1_text = json.dumps(
            {
                "entities": version1["entities"],
                "relations": version1["relations"],
                "attributes": version1["attributes"]
            },
            indent=2,
            sort_keys=True
        ).splitlines(keepends=True)
        
        v2_text = json.dumps(
            {
                "entities": version2["entities"],
                "relations": version2["relations"],
                "attributes": version2["attributes"]
            },
            indent=2,
            sort_keys=True
        ).splitlines(keepends=True)
        
        diff = difflib.unified_diff(
            v1_text,
            v2_text,
            fromfile=version1["version"],
            tofile=version2["version"]
        )
        
        return "".join(diff)
    
    async def tag_version(
        self,
        version_id: str,
        tags: List[str]
    ) -> bool:
        """Add tags to a version"""
        if not self.db:
            return False
        
        version = self.db.query(OntologyVersion).filter(
            OntologyVersion.version == version_id
        ).first()
        
        if not version:
            return False
        
        existing_tags = version.tags or []
        version.tags = list(set(existing_tags + tags))
        self.db.commit()
        
        return True
    
    async def search_versions(
        self,
        query: str,
        search_in: List[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search versions by description, tags, or changes
        
        Args:
            query: Search query
            search_in: Fields to search in (description, tags, changes)
        """
        if not self.db:
            return []
        
        search_fields = search_in or ["description", "tags", "changes"]
        
        # Build search query
        filters = []
        
        if "description" in search_fields:
            filters.append(OntologyVersion.description.ilike(f"%{query}%"))
        
        # Execute search
        versions = self.db.query(OntologyVersion).filter(
            *filters
        ).order_by(OntologyVersion.created_at.desc()).limit(20).all()
        
        return [
            {
                "version": v.version,
                "created_at": v.created_at.isoformat(),
                "description": v.description,
                "is_active": bool(v.is_active)
            }
            for v in versions
        ]
