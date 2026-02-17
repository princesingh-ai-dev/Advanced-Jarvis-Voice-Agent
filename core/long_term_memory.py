"""
Long-term Memory Module - Permanent semantic memory using ChromaDB.
Remembers information forever and finds it by meaning, not just keywords.
"""
import os
import json
import uuid
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from core.command_parser import CommandResult

# ChromaDB for vector storage
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("[WARN] chromadb not available. Install with: pip install chromadb")


class LongTermMemory:
    """
    Permanent semantic memory using ChromaDB vector database.
    
    Features:
    - Store memories with semantic embeddings
    - Find memories by meaning (semantic search)
    - Persist across restarts
    - Categorize memories by type
    """
    
    # Memory categories
    CATEGORIES = [
        "personal",      # User's personal info (name, birthday)
        "preference",    # User preferences (likes, dislikes)
        "fact",          # Facts to remember
        "note",          # Notes and ideas
        "conversation",  # Important conversation context
    ]
    
    def __init__(self, storage_path: str = None):
        """
        Initialize long-term memory.
        
        Args:
            storage_path: Directory to store vector database
        """
        if storage_path is None:
            project_root = Path(__file__).parent.parent
            storage_path = project_root / "memory_data" / "vector_db"
        
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.enabled = CHROMADB_AVAILABLE
        self.client = None
        self.collection = None
        
        if self.enabled:
            self._init_db()
        else:
            print("[WARN] Long-term memory disabled - ChromaDB not available")
    
    def _init_db(self):
        """Initialize ChromaDB."""
        try:
            # Create persistent client
            self.client = chromadb.PersistentClient(
                path=str(self.storage_path),
                settings=Settings(anonymized_telemetry=False)
            )
            
            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name="jarvis_memory",
                metadata={"description": "JARVIS long-term memory"}
            )
            
            count = self.collection.count()
            print(f"[OK] Long-term Memory: {count} memories loaded")
            
        except Exception as e:
            print(f"[ERROR] Could not initialize ChromaDB: {e}")
            self.enabled = False
    
    def store(self, content: str, category: str = "fact", 
              metadata: Dict = None) -> Optional[str]:
        """
        Store a memory.
        
        Args:
            content: The information to remember
            category: Memory category (personal, preference, fact, note)
            metadata: Additional metadata
            
        Returns:
            Memory ID or None if failed
        """
        if not self.enabled or not self.collection:
            return None
        
        try:
            memory_id = str(uuid.uuid4())[:8]
            
            # Build metadata
            meta = {
                "category": category,
                "timestamp": datetime.now().isoformat(),
                "content_preview": content[:100]
            }
            if metadata:
                meta.update(metadata)
            
            # Store in ChromaDB
            self.collection.add(
                documents=[content],
                metadatas=[meta],
                ids=[memory_id]
            )
            
            print(f"[+] Memory stored: {memory_id}")
            return memory_id
            
        except Exception as e:
            print(f"[ERROR] Could not store memory: {e}")
            return None
    
    def search(self, query: str, n_results: int = 5, 
               category: str = None) -> List[Dict]:
        """
        Search memories by semantic similarity.
        
        Args:
            query: What to search for
            n_results: Maximum results to return
            category: Filter by category (optional)
            
        Returns:
            List of matching memories
        """
        if not self.enabled or not self.collection:
            return []
        
        try:
            # Build query
            where_filter = None
            if category:
                where_filter = {"category": category}
            
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                where=where_filter,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results
            memories = []
            if results and results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    memory = {
                        "content": doc,
                        "id": results['ids'][0][i] if results['ids'] else None,
                        "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                        "relevance": 1 - (results['distances'][0][i] if results['distances'] else 0)
                    }
                    memories.append(memory)
            
            return memories
            
        except Exception as e:
            print(f"[ERROR] Could not search memories: {e}")
            return []
    
    def get_all(self, limit: int = 100) -> List[Dict]:
        """Get all stored memories."""
        if not self.enabled or not self.collection:
            return []
        
        try:
            results = self.collection.get(
                limit=limit,
                include=["documents", "metadatas"]
            )
            
            memories = []
            if results and results['documents']:
                for i, doc in enumerate(results['documents']):
                    memory = {
                        "content": doc,
                        "id": results['ids'][i] if results['ids'] else None,
                        "metadata": results['metadatas'][i] if results['metadatas'] else {}
                    }
                    memories.append(memory)
            
            return memories
            
        except Exception as e:
            print(f"[ERROR] Could not get memories: {e}")
            return []
    
    def delete(self, memory_id: str = None, query: str = None) -> bool:
        """
        Delete a memory by ID or by matching content.
        
        Args:
            memory_id: Specific memory ID to delete
            query: Delete memories matching this query
            
        Returns:
            True if deleted successfully
        """
        if not self.enabled or not self.collection:
            return False
        
        try:
            if memory_id:
                self.collection.delete(ids=[memory_id])
                print(f"[-] Memory deleted: {memory_id}")
                return True
            
            if query:
                # Find matching memories first
                results = self.search(query, n_results=5)
                if results:
                    # Delete the most relevant one
                    best_match = results[0]
                    if best_match['id']:
                        self.collection.delete(ids=[best_match['id']])
                        print(f"[-] Memory deleted: {best_match['id']}")
                        return True
            
            return False
            
        except Exception as e:
            print(f"[ERROR] Could not delete memory: {e}")
            return False
    
    def clear_all(self) -> bool:
        """Delete all memories."""
        if not self.enabled or not self.client:
            return False
        
        try:
            self.client.delete_collection("jarvis_memory")
            self.collection = self.client.create_collection(
                name="jarvis_memory",
                metadata={"description": "JARVIS long-term memory"}
            )
            print("[*] All memories cleared")
            return True
        except Exception as e:
            print(f"[ERROR] Could not clear memories: {e}")
            return False
    
    def count(self) -> int:
        """Get number of stored memories."""
        if not self.enabled or not self.collection:
            return 0
        return self.collection.count()
    
    def get_context_for_query(self, query: str, max_context: int = 3) -> str:
        """
        Get relevant memories as context for a query.
        Useful for providing context to LLM.
        
        Args:
            query: The user's query
            max_context: Maximum memories to include
            
        Returns:
            Context string with relevant memories
        """
        memories = self.search(query, n_results=max_context)
        
        if not memories:
            return ""
        
        # Build context string
        context_parts = ["Relevant memories:"]
        for i, mem in enumerate(memories, 1):
            if mem['relevance'] > 0.5:  # Only include relevant ones
                context_parts.append(f"- {mem['content']}")
        
        if len(context_parts) > 1:
            return "\n".join(context_parts)
        return ""
    
    # === Command Handlers ===
    
    def handle_remember(self, params: str, full_text: str) -> CommandResult:
        """Handle 'remember [info]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="Long-term memory not available. Install chromadb."
            )
        
        if not params:
            return CommandResult(
                success=False,
                response="What should I remember? Say 'remember' followed by the information."
            )
        
        # Detect category from content
        content = params.strip()
        category = "fact"
        
        content_lower = content.lower()
        if any(word in content_lower for word in ["my name", "i am", "my birthday", "my age"]):
            category = "personal"
        elif any(word in content_lower for word in ["i like", "i love", "i prefer", "favorite", "i hate"]):
            category = "preference"
        elif any(word in content_lower for word in ["note:", "idea:", "todo:"]):
            category = "note"
        
        memory_id = self.store(content, category=category)
        
        if memory_id:
            return CommandResult(
                success=True,
                response=f"I'll remember that: {content[:50]}{'...' if len(content) > 50 else ''}",
                data={"memory_id": memory_id, "category": category}
            )
        
        return CommandResult(
            success=False,
            response="Could not save that memory. Please try again."
        )
    
    def handle_recall(self, params: str, full_text: str) -> CommandResult:
        """Handle 'what do you remember about [topic]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="Long-term memory not available."
            )
        
        if not params:
            # List all memories
            memories = self.get_all(limit=10)
            if not memories:
                return CommandResult(
                    success=True,
                    response="I don't have any memories stored yet. Say 'remember' to add one."
                )
            
            content_list = [m['content'][:50] + "..." for m in memories[:5]]
            return CommandResult(
                success=True,
                response=f"I remember {len(memories)} things. Recent: {'; '.join(content_list)}",
                data={"count": len(memories)}
            )
        
        # Search for specific topic
        memories = self.search(params, n_results=3)
        
        if not memories:
            return CommandResult(
                success=True,
                response=f"I don't remember anything about '{params}'."
            )
        
        # Return the most relevant 
        best = memories[0]
        response = f"I remember: {best['content']}"
        
        if len(memories) > 1:
            response += f" I also know {len(memories)-1} more related things."
        
        return CommandResult(
            success=True,
            response=response,
            data={"memories": [m['content'] for m in memories]}
        )
    
    def handle_forget(self, params: str, full_text: str) -> CommandResult:
        """Handle 'forget [topic]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="Long-term memory not available."
            )
        
        if not params:
            return CommandResult(
                success=False,
                response="What should I forget? Say 'forget' followed by the topic."
            )
        
        # Check for "everything" or "all"
        if params.lower().strip() in ["everything", "all", "all memories"]:
            if self.clear_all():
                return CommandResult(
                    success=True,
                    response="I've forgotten everything."
                )
            return CommandResult(
                success=False,
                response="Could not clear memories."
            )
        
        if self.delete(query=params):
            return CommandResult(
                success=True,
                response=f"I've forgotten about {params}."
            )
        
        return CommandResult(
            success=False,
            response=f"I couldn't find any memory about '{params}' to forget."
        )
    
    def handle_list_memories(self, params: str, full_text: str) -> CommandResult:
        """Handle 'list memories' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="Long-term memory not available."
            )
        
        memories = self.get_all(limit=20)
        
        if not memories:
            return CommandResult(
                success=True,
                response="No memories stored yet. Say 'remember [info]' to add one."
            )
        
        count = self.count()
        
        # Group by category
        by_category = {}
        for mem in memories:
            cat = mem['metadata'].get('category', 'other')
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(mem['content'][:40])
        
        response = f"I have {count} memories. "
        for cat, items in list(by_category.items())[:3]:
            response += f"{cat.title()}: {len(items)}. "
        
        return CommandResult(
            success=True,
            response=response,
            data={"count": count, "categories": by_category}
        )


# Quick test
if __name__ == "__main__":
    memory = LongTermMemory()
    
    print("=== Long-term Memory Test ===")
    print(f"Enabled: {memory.enabled}")
    print(f"Count: {memory.count()}")
    
    if memory.enabled:
        # Store a test memory
        print("\n1. Storing test memory...")
        mid = memory.store("Test user's favorite color is blue", "preference")
        print(f"   Stored: {mid}")
        
        # Search
        print("\n2. Searching for 'color'...")
        results = memory.search("what color does the user like")
        for r in results:
            print(f"   Found: {r['content']} (relevance: {r['relevance']:.2f})")
        
        # Count
        print(f"\n3. Total memories: {memory.count()}")
    
    print("\nSUCCESS!")
