"""
JARVIS Long-term Memory System
Persistent memory using ChromaDB for semantic search and personalized responses.

Features:
- User profile storage (name, preferences, facts)
- Conversation history with embeddings
- Semantic search for relevant memories
- Automatic context injection for LLM

Author: Prince Singh
"""
import os
import json
import hashlib
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4

# Try to import ChromaDB
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("[WARN] ChromaDB not installed. Long-term memory disabled.")
    print("[INFO] Install with: pip install chromadb sentence-transformers")


class UserProfile:
    """Stores and manages user profile information."""
    
    def __init__(self, profile_path: str):
        self.profile_path = profile_path
        self.data = {
            "name": None,
            "nickname": None,
            "preferences": {},
            "facts": [],
            "interests": [],
            "created_at": None,
            "last_interaction": None
        }
        self._load()
    
    def _load(self):
        """Load profile from disk."""
        try:
            if os.path.exists(self.profile_path):
                with open(self.profile_path, 'r', encoding='utf-8') as f:
                    saved_data = json.load(f)
                    self.data.update(saved_data)
        except Exception as e:
            print(f"[WARN] Could not load user profile: {e}")
    
    def _save(self):
        """Save profile to disk."""
        try:
            self.data["last_interaction"] = datetime.now().isoformat()
            with open(self.profile_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[WARN] Could not save user profile: {e}")
    
    def set_name(self, name: str):
        """Set user's name."""
        self.data["name"] = name
        if self.data["created_at"] is None:
            self.data["created_at"] = datetime.now().isoformat()
        self._save()
    
    def set_nickname(self, nickname: str):
        """Set how JARVIS should address the user."""
        self.data["nickname"] = nickname
        self._save()
    
    def set_preference(self, key: str, value: Any):
        """Set a user preference."""
        self.data["preferences"][key] = value
        self._save()
    
    def add_fact(self, fact: str):
        """Add a fact about the user."""
        if fact not in self.data["facts"]:
            self.data["facts"].append(fact)
            # Keep only last 50 facts
            if len(self.data["facts"]) > 50:
                self.data["facts"] = self.data["facts"][-50:]
            self._save()
    
    def add_interest(self, interest: str):
        """Add a user interest."""
        interest = interest.lower().strip()
        if interest not in self.data["interests"]:
            self.data["interests"].append(interest)
            self._save()
    
    def remove_fact(self, fact: str):
        """Remove a fact about the user."""
        if fact in self.data["facts"]:
            self.data["facts"].remove(fact)
            self._save()
    
    def get_display_name(self) -> str:
        """Get the name to use when addressing user."""
        return self.data["nickname"] or self.data["name"] or "Sir"
    
    def get_context_string(self) -> str:
        """Get profile as context string for LLM."""
        parts = []
        
        if self.data["name"]:
            parts.append(f"User's name is {self.data['name']}")
        
        if self.data["nickname"]:
            parts.append(f"Address user as '{self.data['nickname']}'")
        
        if self.data["preferences"]:
            prefs = ", ".join(f"{k}: {v}" for k, v in self.data["preferences"].items())
            parts.append(f"Preferences: {prefs}")
        
        if self.data["facts"]:
            # Include last 10 facts
            recent_facts = self.data["facts"][-10:]
            parts.append(f"Known facts: {'; '.join(recent_facts)}")
        
        if self.data["interests"]:
            parts.append(f"Interests: {', '.join(self.data['interests'])}")
        
        return "\n".join(parts) if parts else "No user profile information available."
    
    def to_dict(self) -> dict:
        """Get profile as dictionary."""
        return self.data.copy()


class JarvisMemory:
    """
    Long-term memory system using ChromaDB.
    Stores conversations with embeddings for semantic search.
    """
    
    def __init__(self, data_dir: str = None, user_id: str = "default"):
        """
        Initialize the memory system.
        
        Args:
            data_dir: Directory to store memory data
            user_id: User identifier for multi-user support
        """
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'memory_data')
        
        self.data_dir = data_dir
        self.user_id = user_id
        self.user_dir = os.path.join(data_dir, user_id)
        
        # Create directories
        os.makedirs(self.user_dir, exist_ok=True)
        
        # Initialize user profile
        profile_path = os.path.join(self.user_dir, 'profile.json')
        self.profile = UserProfile(profile_path)
        
        # Initialize ChromaDB
        self.client = None
        self.conversations = None
        self.facts = None
        
        if CHROMADB_AVAILABLE:
            self._init_chromadb()
        
        print(f"[OK] Memory system initialized for user: {user_id}")
    
    def _init_chromadb(self):
        """Initialize ChromaDB collections."""
        try:
            # Use persistent storage
            self.client = chromadb.PersistentClient(
                path=os.path.join(self.user_dir, 'chromadb')
            )
            
            # Collection for conversations
            self.conversations = self.client.get_or_create_collection(
                name="conversations",
                metadata={"description": "User conversation history"}
            )
            
            # Collection for facts/memories
            self.facts = self.client.get_or_create_collection(
                name="facts",
                metadata={"description": "User facts and memories"}
            )
            
            print(f"[OK] ChromaDB initialized with {self.conversations.count()} conversations, {self.facts.count()} facts")
            
        except Exception as e:
            print(f"[ERROR] ChromaDB initialization failed: {e}")
            self.client = None
    
    def remember(self, text: str, memory_type: str = "fact") -> dict:
        """
        Store a memory or fact.
        
        Args:
            text: The text to remember
            memory_type: "fact" for user facts, "conversation" for chat history
            
        Returns:
            Result dict with success status
        """
        if not CHROMADB_AVAILABLE or self.facts is None:
            # Fallback: store as fact in profile
            self.profile.add_fact(text)
            return {"success": True, "message": "Stored in profile (ChromaDB unavailable)"}
        
        try:
            memory_id = str(uuid4())
            timestamp = datetime.now().isoformat()
            
            if memory_type == "fact":
                self.facts.add(
                    ids=[memory_id],
                    documents=[text],
                    metadatas=[{
                        "type": "fact",
                        "timestamp": timestamp,
                        "user_id": self.user_id
                    }]
                )
                # Also add to profile for quick access
                self.profile.add_fact(text)
            else:
                self.conversations.add(
                    ids=[memory_id],
                    documents=[text],
                    metadatas=[{
                        "type": "conversation",
                        "timestamp": timestamp,
                        "user_id": self.user_id
                    }]
                )
            
            return {"success": True, "memory_id": memory_id}
            
        except Exception as e:
            print(f"[ERROR] Failed to store memory: {e}")
            return {"success": False, "error": str(e)}
    
    def store_conversation(self, user_message: str, assistant_response: str):
        """
        Store a conversation exchange.
        
        Args:
            user_message: What the user said
            assistant_response: What JARVIS responded
        """
        if not CHROMADB_AVAILABLE or self.conversations is None:
            return
        
        try:
            # Create a combined document for context
            combined = f"User: {user_message}\nJarvis: {assistant_response}"
            
            memory_id = str(uuid4())
            timestamp = datetime.now().isoformat()
            
            self.conversations.add(
                ids=[memory_id],
                documents=[combined],
                metadatas=[{
                    "type": "exchange",
                    "user_message": user_message[:500],  # Truncate for metadata
                    "timestamp": timestamp,
                    "user_id": self.user_id
                }]
            )
        except Exception as e:
            print(f"[WARN] Failed to store conversation: {e}")
    
    def search(self, query: str, limit: int = 5, search_type: str = "all") -> List[str]:
        """
        Semantic search for relevant memories.
        
        Args:
            query: Search query
            limit: Maximum results to return
            search_type: "facts", "conversations", or "all"
            
        Returns:
            List of relevant memory texts
        """
        results = []
        
        if not CHROMADB_AVAILABLE:
            # Fallback: simple keyword search in profile facts
            query_lower = query.lower()
            for fact in self.profile.data.get("facts", []):
                if any(word in fact.lower() for word in query_lower.split()):
                    results.append(fact)
            return results[:limit]
        
        try:
            if search_type in ("facts", "all") and self.facts:
                fact_results = self.facts.query(
                    query_texts=[query],
                    n_results=limit
                )
                if fact_results and fact_results['documents']:
                    results.extend(fact_results['documents'][0])
            
            if search_type in ("conversations", "all") and self.conversations:
                conv_results = self.conversations.query(
                    query_texts=[query],
                    n_results=limit
                )
                if conv_results and conv_results['documents']:
                    results.extend(conv_results['documents'][0])
            
        except Exception as e:
            print(f"[WARN] Memory search error: {e}")
        
        return results[:limit]
    
    def get_relevant_context(self, query: str, max_tokens: int = 500) -> str:
        """
        Get relevant context for a query to inject into LLM prompt.
        
        Args:
            query: The user's current query
            max_tokens: Approximate max length of context
            
        Returns:
            Context string with relevant memories
        """
        context_parts = []
        
        # Add user profile
        profile_context = self.profile.get_context_string()
        if profile_context and profile_context != "No user profile information available.":
            context_parts.append(f"[User Profile]\n{profile_context}")
        
        # Search for relevant memories
        relevant_memories = self.search(query, limit=3, search_type="all")
        
        if relevant_memories:
            memories_text = "\n".join(f"- {m[:200]}" for m in relevant_memories)
            context_parts.append(f"[Relevant Memories]\n{memories_text}")
        
        context = "\n\n".join(context_parts)
        
        # Truncate if too long
        if len(context) > max_tokens * 4:  # Rough char estimate
            context = context[:max_tokens * 4] + "..."
        
        return context
    
    def forget(self, query: str) -> dict:
        """
        Forget memories matching a query.
        
        Args:
            query: What to forget
            
        Returns:
            Result dict
        """
        forgotten_count = 0
        
        # Remove from profile facts
        facts_to_remove = []
        for fact in self.profile.data.get("facts", []):
            if query.lower() in fact.lower():
                facts_to_remove.append(fact)
        
        for fact in facts_to_remove:
            self.profile.remove_fact(fact)
            forgotten_count += 1
        
        # Remove from ChromaDB (if available)
        if CHROMADB_AVAILABLE and self.facts:
            try:
                # Search for matching facts
                results = self.facts.query(
                    query_texts=[query],
                    n_results=10
                )
                
                if results and results['ids'] and results['ids'][0]:
                    self.facts.delete(ids=results['ids'][0])
                    forgotten_count += len(results['ids'][0])
                    
            except Exception as e:
                print(f"[WARN] Error forgetting from ChromaDB: {e}")
        
        return {
            "success": True,
            "forgotten_count": forgotten_count,
            "message": f"Forgot {forgotten_count} memories matching '{query}'"
        }
    
    def get_stats(self) -> dict:
        """Get memory statistics."""
        stats = {
            "user_id": self.user_id,
            "profile_name": self.profile.data.get("name"),
            "facts_in_profile": len(self.profile.data.get("facts", [])),
            "chromadb_available": CHROMADB_AVAILABLE
        }
        
        if CHROMADB_AVAILABLE and self.conversations and self.facts:
            stats["conversations_stored"] = self.conversations.count()
            stats["facts_stored"] = self.facts.count()
        
        return stats
    
    def get_all_facts(self) -> List[str]:
        """Get all stored facts about the user."""
        facts = list(self.profile.data.get("facts", []))
        
        if CHROMADB_AVAILABLE and self.facts:
            try:
                all_facts = self.facts.get()
                if all_facts and all_facts['documents']:
                    for doc in all_facts['documents']:
                        if doc not in facts:
                            facts.append(doc)
            except Exception as e:
                print(f"[WARN] Error getting facts: {e}")
        
        return facts
    
    def clear_all(self) -> dict:
        """Clear all memories (use with caution!)."""
        try:
            # Clear profile facts
            self.profile.data["facts"] = []
            self.profile._save()
            
            # Clear ChromaDB
            if CHROMADB_AVAILABLE and self.client:
                try:
                    self.client.delete_collection("conversations")
                    self.client.delete_collection("facts")
                    self._init_chromadb()  # Recreate empty collections
                except:
                    pass
            
            return {"success": True, "message": "All memories cleared"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}


# Singleton instance for global access
_memory_instance: Optional[JarvisMemory] = None


def get_memory(user_id: str = "default", data_dir: str = None) -> JarvisMemory:
    """Get or create the global memory instance."""
    global _memory_instance
    
    if _memory_instance is None or _memory_instance.user_id != user_id:
        _memory_instance = JarvisMemory(data_dir=data_dir, user_id=user_id)
    
    return _memory_instance


# CLI for testing
if __name__ == "__main__":
    import sys
    
    memory = get_memory("test_user")
    
    if "--remember" in sys.argv:
        idx = sys.argv.index("--remember")
        if idx + 1 < len(sys.argv):
            fact = sys.argv[idx + 1]
            result = memory.remember(fact)
            print(f"Remembered: {result}")
    
    elif "--search" in sys.argv:
        idx = sys.argv.index("--search")
        if idx + 1 < len(sys.argv):
            query = sys.argv[idx + 1]
            results = memory.search(query)
            print(f"Found {len(results)} results:")
            for r in results:
                print(f"  - {r}")
    
    elif "--stats" in sys.argv:
        stats = memory.get_stats()
        print("Memory Stats:")
        for k, v in stats.items():
            print(f"  {k}: {v}")
    
    elif "--facts" in sys.argv:
        facts = memory.get_all_facts()
        print(f"All facts ({len(facts)}):")
        for f in facts:
            print(f"  - {f}")
    
    else:
        # Interactive test
        print("Testing memory system...")
        memory.profile.set_name("Test User")
        memory.remember("User likes Python programming")
        memory.remember("User is working on a JARVIS project")
        
        print(f"\nStats: {memory.get_stats()}")
        print(f"\nContext for 'Python': {memory.get_relevant_context('Python')}")
