"""Metadata LLM client for generating and updating document corpus metadata."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import re

from app.settings import AppSettings


class MetadataLLMClient:
    """LLM client for generating comprehensive metadata about the document corpus."""

    def __init__(self, settings: AppSettings) -> None:
        """Initialize the metadata LLM client.
        
        Args:
            settings: Application settings containing LLM configuration
        """
        self._logger = logging.getLogger(__name__)
        self._logger.setLevel(logging.INFO)
        
        # Load metadata model config from YAML
        config = settings._load_config_yaml()
        metadata_config = config.get("llm", {}).get("metadata_model", {})
        
        self._endpoint = metadata_config.get("endpoint", settings.llm_endpoint or "http://ollama:11434")
        self._model = metadata_config.get("model", "qwen2.5:3b")
        self._timeout = metadata_config.get("timeout_seconds", 180)
        self._max_context_chars = metadata_config.get("max_context_chars", 50000)
        self._prompt = metadata_config.get("prompt", self._default_prompt())
        
        # Store metadata in a writable location (not in read-only data source)
        # Use /tmp or a dedicated metadata directory
        metadata_dir = Path("/app/metadata")
        metadata_dir.mkdir(parents=True, exist_ok=True)
        self._metadata_file = metadata_dir / "corpus_metadata.json"
        
        self._logger.info(
            "Initialized MetadataLLMClient with model '%s' at endpoint '%s', metadata file: %s",
            self._model,
            self._endpoint,
            self._metadata_file,
        )

    def _compute_corpus_checksum(self, documents: List[Dict[str, Any]]) -> str:
        """Compute a checksum of the corpus structure based on file paths.
        
        This creates a hash of all file paths sorted alphabetically to detect
        any additions, deletions, or renames in the corpus.
        
        Args:
            documents: List of document records with path information
            
        Returns:
            Hexadecimal checksum string
        """
        # Extract and sort all paths
        paths = sorted([doc.get("path", "") for doc in documents])
        
        # Create a stable string representation
        paths_string = "\n".join(paths)
        
        # Compute SHA256 hash
        checksum = hashlib.sha256(paths_string.encode("utf-8")).hexdigest()
        
        self._logger.debug(
            "Computed corpus checksum: %s (from %d files)",
            checksum,
            len(paths),
        )
        
        return checksum

    @staticmethod
    def _default_prompt() -> str:
        return """You are a metadata analyst for GreenHorizon's document management system. 
Generate a comprehensive metadata report for the provided documents. Include:

1. **Document Inventory**: List all documents with their types and key characteristics

2. **Content Summary**: High-level overview of the information contained

3. **Key Entities**: Extract and list ALL entities found:
   - **People**: Full names of all individuals mentioned (especially email senders/recipients, authors, team members)
   - **Projects**: All project names (e.g., EcoFlex, AquaSentinel, etc.)
   - **Products**: Product names and components
   - **Locations**: Cities, countries, offices
   - **Dates**: Important dates and timelines

4. **Email Communications**: For all email files (.eml):
   - List each sender's name and count of emails they sent
   - Include the file paths and subjects of emails from each sender
   - Example format:
     - **Camille Fontaine** (7 emails):
       - email_1_camille_to_team.eml - "Subject: Dashboard Ready"
       - animation_brief.eml - "Subject: Animation Plan"

5. **Topics and Themes**: Main subjects and categories covered

6. **Relationships**: How documents relate to each other

7. **Data Assets**: Images, charts, tables, and other embedded content

8. **Quality Notes**: Any missing information, unclear content, or issues found

IMPORTANT: 
- Be exhaustive in entity extraction, especially for people's names from emails
- Include file paths for emails when listing them by sender
- Extract names from "Name <email@domain>" format in email headers
- List ALL emails from each person, not just a sample

Format the report as structured markdown for easy parsing and reference."""

    async def generate_metadata(
        self,
        documents: List[Dict[str, Any]],
        incremental: bool = False,
    ) -> Dict[str, Any]:
        """Generate metadata for a set of documents.
        
        Args:
            documents: List of document records with path, metadata, and stats
            incremental: If True, update existing metadata; if False, regenerate from scratch
            
        Returns:
            Dictionary containing generated metadata
        """
        self._logger.info(
            "Generating metadata for %d documents (incremental=%s)",
            len(documents),
            incremental,
        )
        
        # Compute current corpus checksum
        current_checksum = self._compute_corpus_checksum(documents)
        
        # Load existing metadata if incremental update
        existing_metadata = {}
        if incremental and self._metadata_file.exists():
            try:
                with open(self._metadata_file, "r", encoding="utf-8") as f:
                    existing_metadata = json.load(f)
            except Exception as e:
                self._logger.warning("Failed to load existing metadata: %s", e)
        
        # Check if metadata already exists and corpus hasn't changed
        if self._metadata_file.exists():
            try:
                with open(self._metadata_file, "r", encoding="utf-8") as f:
                    existing_metadata = json.load(f)
                
                stored_checksum = existing_metadata.get("_system", {}).get("corpus_checksum")
                
                if stored_checksum == current_checksum:
                    self._logger.info(
                        "Corpus checksum unchanged (%s), skipping metadata regeneration",
                        current_checksum[:16],
                    )
                    return existing_metadata
                else:
                    self._logger.info(
                        "Corpus checksum changed (old: %s, new: %s), regenerating metadata",
                        stored_checksum[:16] if stored_checksum else "none",
                        current_checksum[:16],
                    )
            except Exception as e:
                self._logger.warning("Failed to check existing checksum: %s", e)
        
        # Build context from documents
        context = self._build_document_context(documents, existing_metadata)
        
        # Truncate context if too large
        if len(context) > self._max_context_chars:
            self._logger.warning(
                "Context too large (%d chars), truncating to %d chars",
                len(context),
                self._max_context_chars,
            )
            context = context[:self._max_context_chars] + "\n\n[... context truncated ...]"
        
        # Generate metadata using LLM
        prompt = self._build_metadata_prompt(context, incremental, existing_metadata)
        
        try:
            response = await self._call_llm(prompt)
            
            # Parse the response and structure it
            metadata = self._parse_metadata_response(response, existing_metadata)
            
            # Add system metadata including the checksum
            metadata["_system"] = {
                "generated_at": datetime.utcnow().isoformat(),
                "document_count": len(documents),
                "incremental": incremental,
                "model": self._model,
                "corpus_checksum": current_checksum,
            }
            
            # Save metadata to file
            self._save_metadata(metadata)
            
            self._logger.info("Successfully generated metadata with %d top-level keys", len(metadata))
            return metadata
            
        except Exception as e:
            self._logger.error("Failed to generate metadata: %s", e, exc_info=True)
            return existing_metadata if existing_metadata else {"error": str(e)}

    async def update_metadata_incremental(
        self,
        new_documents: List[Dict[str, Any]],
        deleted_paths: List[str] | None = None,
        all_documents: List[Dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        """Update metadata incrementally when documents are added or removed.
        
        Args:
            new_documents: List of newly added document records
            deleted_paths: List of paths for deleted documents
            all_documents: Optional list of all current documents (for checksum). If not provided,
                          checksum will be updated based on existing metadata
            
        Returns:
            Updated metadata dictionary
        """
        self._logger.info(
            "Updating metadata incrementally: %d new documents, %d deleted",
            len(new_documents),
            len(deleted_paths) if deleted_paths else 0,
        )
        
        # Load existing metadata
        existing_metadata = self.load_metadata()
        
        # Compute new checksum if all_documents provided
        new_checksum = None
        if all_documents is not None:
            new_checksum = self._compute_corpus_checksum(all_documents)
            stored_checksum = existing_metadata.get("_system", {}).get("corpus_checksum")
            
            # If checksum hasn't changed, skip update
            if stored_checksum == new_checksum and not new_documents and not deleted_paths:
                self._logger.info(
                    "Corpus checksum unchanged (%s), skipping metadata update",
                    new_checksum[:16],
                )
                return existing_metadata
            
            self._logger.info(
                "Corpus checksum changed (old: %s, new: %s)",
                stored_checksum[:16] if stored_checksum else "none",
                new_checksum[:16],
            )
        
        # Build update context
        update_info = {
            "new_documents": [
                {
                    "path": doc.get("path"),
                    "type": Path(doc.get("path", "")).suffix,
                    "metadata": doc.get("metadata", {}),
                    "chunk_count": doc.get("chunk_count", 0),
                }
                for doc in new_documents
            ],
            "deleted_paths": deleted_paths or [],
        }
        
        context = json.dumps(update_info, indent=2)
        
        prompt = f"""{self._prompt}

**INCREMENTAL UPDATE**

Previous metadata summary:
{json.dumps(existing_metadata.get("summary", {}), indent=2)}

Changes to process:
{context}

Please update the metadata to reflect these changes. Focus on:
1. Adding information about new documents
2. Removing references to deleted documents
3. Updating entity lists, topics, and relationships
4. Maintaining consistency with existing metadata

Provide the UPDATED metadata in the same structured format."""
        
        try:
            response = await self._call_llm(prompt)
            metadata = self._parse_metadata_response(response, existing_metadata)
            
            # Add system metadata with updated checksum
            metadata["_system"] = {
                "updated_at": datetime.utcnow().isoformat(),
                "new_documents": len(new_documents),
                "deleted_documents": len(deleted_paths) if deleted_paths else 0,
                "incremental": True,
                "model": self._model,
            }
            
            # Include new checksum if computed
            if new_checksum:
                metadata["_system"]["corpus_checksum"] = new_checksum
            elif "corpus_checksum" in existing_metadata.get("_system", {}):
                # Preserve existing checksum if we didn't recompute
                metadata["_system"]["corpus_checksum"] = existing_metadata["_system"]["corpus_checksum"]
            
            # Save updated metadata
            self._save_metadata(metadata)
            
            self._logger.info("Successfully updated metadata incrementally")
            return metadata
            
        except Exception as e:
            self._logger.error("Failed to update metadata: %s", e, exc_info=True)
            return existing_metadata

    def load_metadata(self) -> Dict[str, Any]:
        """Load existing metadata from file.
        
        Returns:
            Metadata dictionary, or empty dict if not found
        """
        if not self._metadata_file.exists():
            self._logger.debug("No existing metadata file found")
            return {}
        
        try:
            with open(self._metadata_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            self._logger.error("Failed to load metadata: %s", e)
            return {}

    def get_metadata_summary(self) -> str:
        """Get a concise summary of the corpus metadata for query augmentation.
        
        Returns:
            String summary of key metadata
        """
        metadata = self.load_metadata()
        
        if not metadata:
            return "No corpus metadata available."
        
        summary_parts = []
        
        # Add document inventory summary
        if "summary" in metadata:
            summary_parts.append(f"**Overview**: {metadata['summary']}")
        
        # Add key entities
        if "entities" in metadata:
            entities = metadata["entities"]
            if "projects" in entities:
                summary_parts.append(f"**Projects**: {', '.join(entities['projects'][:10])}")
            if "people" in entities:
                summary_parts.append(f"**People**: {', '.join(entities['people'][:15])}")
            # Add email mapping for better query augmentation
            if "emails" in entities and entities["emails"]:
                email_summary = []
                for person, emails in list(entities["emails"].items())[:5]:
                    email_summary.append(f"{person} ({len(emails)} emails)")
                if email_summary:
                    summary_parts.append(f"**Email senders**: {', '.join(email_summary)}")
        
        # Add topics
        if "topics" in metadata:
            summary_parts.append(f"**Topics**: {', '.join(metadata['topics'][:10])}")
        
        return "\n".join(summary_parts) if summary_parts else "Limited metadata available."

    def _build_document_context(
        self,
        documents: List[Dict[str, Any]],
        existing_metadata: Dict[str, Any],
    ) -> str:
        """Build context string from document list."""
        doc_summaries = []
        
        # Track emails separately for better entity extraction
        emails_by_sender: Dict[str, List[Dict[str, Any]]] = {}
        people_set = set()
        
        # Group by project/category
        by_project: Dict[str, List[Dict[str, Any]]] = {}
        
        for doc in documents:
            path = doc.get("path", "")
            project = doc.get("metadata", {}).get("project", "Unknown")
            metadata = doc.get("metadata", {})
            
            if project not in by_project:
                by_project[project] = []
            
            doc_info = {
                "path": path,
                "type": Path(path).suffix,
                "chunks": doc.get("chunk_count", 0),
                "metadata": metadata,
            }
            by_project[project].append(doc_info)
            
            # Extract email-specific information
            if Path(path).suffix == ".eml":
                sender = metadata.get("from", "")
                if sender:
                    # Extract name and email from "Name <email>" format
                    sender_clean = sender
                    import re
                    match = re.search(r'([^<]+?)\s*<([^>]+)>', sender)
                    if match:
                        sender_clean = match.group(1).strip()
                    
                    if sender_clean not in emails_by_sender:
                        emails_by_sender[sender_clean] = []
                    
                    emails_by_sender[sender_clean].append({
                        "path": path,
                        "subject": metadata.get("subject", "(no subject)"),
                        "to": metadata.get("to", ""),
                        "date": metadata.get("date", ""),
                    })
                    
                    people_set.add(sender_clean)
                
                # Extract recipients
                for recipient in [metadata.get("to", ""), metadata.get("cc", "")]:
                    if recipient:
                        # Split multiple recipients
                        for recip in recipient.split(","):
                            match = re.search(r'([^<]+?)\s*<', recip)
                            if match:
                                people_set.add(match.group(1).strip())
        
        # Build context by project
        for project, docs in sorted(by_project.items()):
            doc_summaries.append(f"\n## {project} ({len(docs)} documents)")
            for doc in docs[:30]:  # Increased limit
                doc_summaries.append(
                    f"- {doc['path']} ({doc['type']}, {doc['chunks']} chunks)"
                )
                # Add email metadata inline
                if doc['type'] == '.eml':
                    meta = doc['metadata']
                    if meta.get('from'):
                        doc_summaries.append(f"  From: {meta['from']}")
                    if meta.get('subject'):
                        doc_summaries.append(f"  Subject: {meta['subject']}")
            if len(docs) > 30:
                doc_summaries.append(f"... and {len(docs) - 30} more documents")
        
        # Add email summary section
        if emails_by_sender:
            doc_summaries.append("\n## EMAIL SUMMARY")
            doc_summaries.append(f"Total emails tracked: {sum(len(v) for v in emails_by_sender.values())}")
            doc_summaries.append("\n### Emails by Sender:")
            for sender, emails in sorted(emails_by_sender.items()):
                doc_summaries.append(f"\n**{sender}** ({len(emails)} emails):")
                for email in emails[:10]:  # Limit per sender
                    doc_summaries.append(f"  - {Path(email['path']).name}")
                    doc_summaries.append(f"    Subject: {email['subject']}")
                if len(emails) > 10:
                    doc_summaries.append(f"  ... and {len(emails) - 10} more emails")
        
        # Add people summary
        if people_set:
            doc_summaries.append(f"\n### People identified: {', '.join(sorted(people_set)[:30])}")
            if len(people_set) > 30:
                doc_summaries.append(f"... and {len(people_set) - 30} more")
        
        return "\n".join(doc_summaries)

    def _build_metadata_prompt(
        self,
        context: str,
        incremental: bool,
        existing_metadata: Dict[str, Any],
    ) -> str:
        """Build the prompt for metadata generation."""
        if incremental and existing_metadata:
            return f"""{self._prompt}

**INCREMENTAL UPDATE**

Previous metadata:
{json.dumps(existing_metadata, indent=2)[:2000]}

New documents to incorporate:
{context}

Please update the metadata to include information about the new documents while preserving existing metadata."""
        else:
            return f"""{self._prompt}

Documents to analyze:
{context}

Generate comprehensive metadata for the entire corpus."""

    async def _call_llm(self, prompt: str) -> str:
        """Call the LLM API to generate metadata.
        
        Args:
            prompt: The prompt to send to the LLM
            
        Returns:
            Response text from the LLM
        """
        payload = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False,
        }
        
        self._logger.debug(
            "Calling metadata LLM: endpoint=%s, model=%s, prompt_length=%d",
            self._endpoint,
            self._model,
            len(prompt),
        )
        
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._endpoint}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                
                # Extract content
                content = self._extract_content(result)
                if not content:
                    raise ValueError("Empty response from LLM")
                
                return content
                
        except Exception as e:
            self._logger.error("LLM call failed: %s", e, exc_info=True)
            raise

    def _extract_content(self, payload: dict) -> str | None:
        """Extract content from LLM response payload."""
        # Try Ollama format
        message = payload.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                return content
        
        # Try OpenAI format
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                text = first.get("text") or first.get("message", {}).get("content")
                if isinstance(text, str):
                    return text
        
        return None

    def _parse_metadata_response(
        self,
        response: str,
        existing_metadata: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Parse LLM response into structured metadata.
        
        Args:
            response: Raw text response from LLM
            existing_metadata: Previous metadata to merge with
            
        Returns:
            Structured metadata dictionary
        """
        # Try to extract JSON if present
        try:
            # Look for JSON blocks
            if "```json" in response:
                json_start = response.index("```json") + 7
                json_end = response.index("```", json_start)
                json_str = response[json_start:json_end].strip()
                return json.loads(json_str)
        except (ValueError, json.JSONDecodeError):
            pass
        
        # Otherwise, structure the markdown response
        metadata = existing_metadata.copy() if existing_metadata else {}

        # Extract sections from markdown
        sections = self._extract_markdown_sections(response)

        # Normalize section keys and map to metadata fields.
        # Handles numbered headers like "1. Document Inventory" or "## Document Inventory".
        def _normalize_key(k: str) -> str:
            # remove leading numbering and punctuation, lower-case
            return re.sub(r"^[\d\s\.-]+", "", k).strip().lower()

        for key, content in sections.items():
            nk = _normalize_key(key)
            if "document inventory" in nk or "inventory" == nk:
                metadata["inventory"] = content
                continue
            if "content summary" in nk or nk.startswith("content summary") or nk.startswith("summary"):
                metadata["summary"] = content
                continue
            if "key entities" in nk or nk.startswith("key entities") or nk == "entities" or "entities" in nk:
                metadata["entities"] = self._parse_entities(content)
                continue
            if "topics and themes" in nk or "topics" in nk or "themes" in nk:
                metadata["topics"] = self._parse_list(content)
                continue
            if "relationships" in nk:
                metadata["relationships"] = content
                continue

        # Store raw response for reference (always overwrite with latest)
        metadata["_raw_response"] = response

        return metadata

    def _extract_markdown_sections(self, text: str) -> Dict[str, str]:
        """Extract sections from markdown text."""
        sections = {}
        current_section = None
        current_content = []
        
        for line in text.split("\n"):
            # Check for headers
            if line.startswith("##") or line.startswith("**"):
                # Save previous section
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                
                # Start new section
                current_section = line.strip("#* ").strip(":")
                current_content = []
            elif current_section:
                current_content.append(line)
        
        # Save last section
        if current_section:
            sections[current_section] = "\n".join(current_content).strip()
        
        return sections

    def _parse_entities(self, text: str) -> Dict[str, List[str]]:
        """Parse entities from text into structured format."""
        entities = {
            "people": [],
            "projects": [],
            "products": [],
            "locations": [],
            "dates": [],
            "emails": {},  # sender -> list of emails
        }
        
        current_type = None
        current_person_for_emails = None
        
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            
            # Detect entity type
            line_lower = line.lower()
            
            # Check for email communications section
            if "email communications" in line_lower or "emails by sender" in line_lower:
                current_type = "emails"
                continue
            
            if "people" in line_lower or "person" in line_lower:
                current_type = "people"
                current_person_for_emails = None
            elif "project" in line_lower:
                current_type = "projects"
                current_person_for_emails = None
            elif "product" in line_lower:
                current_type = "products"
                current_person_for_emails = None
            elif "location" in line_lower:
                current_type = "locations"
                current_person_for_emails = None
            elif "date" in line_lower:
                current_type = "dates"
                current_person_for_emails = None
            elif current_type == "emails":
                # Look for person name with email count: **Name** (X emails):s
                person_match = re.match(r'\*\*([^*]+)\*\*\s*\((\d+)\s+emails?\)', line)
                if person_match:
                    person_name = person_match.group(1).strip()
                    current_person_for_emails = person_name
                    if person_name not in entities["emails"]:
                        entities["emails"][person_name] = []
                    if person_name not in entities["people"]:
                        entities["people"].append(person_name)
                elif current_person_for_emails and (line.startswith("-") or line.startswith("*")):
                    # This is an email file
                    email_info = line.lstrip("-* ").strip()
                    entities["emails"][current_person_for_emails].append(email_info)
            elif current_type and (line.startswith("-") or line.startswith("*")):
                # Extract list item
                item = line.lstrip("-* ").strip()
                # Remove markdown formatting and extra info in parentheses for names
                if current_type == "people":
                    # Extract clean name: "Name (role)" -> "Name"
                    item = re.sub(r'\s*\([^)]*\)\s*', '', item)
                if item and item not in entities[current_type]:
                    entities[current_type].append(item)
        
        return entities

    def _parse_list(self, text: str) -> List[str]:
        """Parse bullet list from text."""
        items = []
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("-") or line.startswith("*"):
                item = line.lstrip("-* ").strip()
                if item:
                    items.append(item)
        return items

    def _save_metadata(self, metadata: Dict[str, Any]) -> None:
        """Save metadata to file.
        
        Args:
            metadata: Metadata dictionary to save
        """
        try:
            self._metadata_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self._metadata_file, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            self._logger.info("Saved metadata to %s", self._metadata_file)
            
        except Exception as e:
            self._logger.error("Failed to save metadata: %s", e)
            raise
