"""
LLM Brain - Smart Q&A Integration using Groq API (Free & Fast)
Provides intelligent conversational responses with context memory
"""
import os
import json
import requests
from typing import Optional, List, Dict
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


class ConversationMemory:
    """Manages conversation history for context-aware responses."""
    
    def __init__(self, max_messages: int = 20):
        """
        Initialize conversation memory.
        
        Args:
            max_messages: Maximum messages to retain in memory
        """
        self.max_messages = max_messages
        self.messages: List[Dict[str, str]] = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
    def add_message(self, role: str, content: str):
        """Add a message to the conversation history."""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        
        # Trim old messages if exceeding limit
        if len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages:]
    
    def get_context(self) -> List[Dict[str, str]]:
        """Get conversation context for LLM."""
        return [{"role": m["role"], "content": m["content"]} for m in self.messages]
    
    def clear(self):
        """Clear conversation history."""
        self.messages = []
        
    def save_session(self, filepath: str):
        """Save conversation to file (anonymized)."""
        data = {
            "session_id": self.session_id,
            "messages": self.messages,
            "saved_at": datetime.now().isoformat()
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    def get_summary(self) -> str:
        """Get a brief summary of the conversation."""
        if not self.messages:
            return "No conversation history."
        return f"Session {self.session_id}: {len(self.messages)} messages"


class LLMBrain:
    """
    Smart Q&A using Groq API (free tier available).
    Provides fast, intelligent responses with conversation memory and long-term memory.
    """
    
    # Groq API endpoint
    GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
    
    # System prompt for Jarvis personality - optimized for concise, accurate responses
    SYSTEM_PROMPT = """You are Jarvis, an advanced AI voice assistant inspired by Iron Man's J.A.R.V.I.S.

CRITICAL RULES:
1. Keep responses SHORT (1-3 sentences max for simple queries)
2. Speak naturally as if in conversation
3. Be accurate and helpful
4. No unnecessary greetings or sign-offs in responses
5. Answer directly without preamble like "Sure!" or "Of course!"
6. USE the user's information below to personalize responses

Your personality:
- Professional yet warm
- Witty when appropriate
- Confident and knowledgeable
- Slightly formal British butler style

Current date/time: {datetime}

{user_context}

MEMORY COMMANDS:
- If user says "remember that..." -> respond "I'll remember that" and the info will be saved
- If user asks "what do you know about me" -> summarize their profile
- If user says "forget..." -> confirm what you forgot

For commands (open app, volume, etc.), the system handles those - just confirm the action briefly.
For questions, provide direct, accurate answers optimized for speech."""

    def __init__(self, api_key: Optional[str] = None, user_id: str = "default"):
        """
        Initialize the LLM Brain.
        
        Args:
            api_key: Groq API key (or set GROQ_API_KEY env variable)
            user_id: User ID for personalized memory
        """
        self.api_key = api_key or os.getenv("GROQ_API_KEY", "")
        self.memory = ConversationMemory()
        self.model = "llama-3.1-8b-instant"  # Fast, free model on Groq
        self.enabled = bool(self.api_key)
        self.user_id = user_id
        
        # Initialize long-term memory
        self.long_term_memory = None
        try:
            from core.memory import get_memory
            self.long_term_memory = get_memory(user_id=user_id)
            print(f"[OK] Long-term memory enabled for user: {user_id}")
        except ImportError:
            print("[INFO] Long-term memory not available")
        except Exception as e:
            print(f"[WARN] Long-term memory error: {e}")
        
        if not self.enabled:
            print("[WARN] No GROQ_API_KEY found. LLM features disabled.")
            print("[INFO] Get a free API key at: https://console.groq.com/keys")
    
    def _get_system_prompt(self, query: str = "") -> str:
        """Get system prompt with current datetime and user context."""
        user_context = ""
        
        if self.long_term_memory:
            try:
                user_context = self.long_term_memory.get_relevant_context(query)
            except Exception as e:
                print(f"[WARN] Could not get memory context: {e}")
        
        return self.SYSTEM_PROMPT.format(
            datetime=datetime.now().strftime("%A, %B %d, %Y at %I:%M %p"),
            user_context=user_context if user_context else "[No user profile available yet]"
        )
    
    def _preprocess_question(self, question: str) -> str:
        """Clean and optimize the question for better LLM understanding."""
        # Remove filler words that might confuse the model
        fillers = ["um", "uh", "like", "you know", "actually", "basically"]
        words = question.split()
        words = [w for w in words if w.lower() not in fillers]
        question = " ".join(words)
        
        # Expand common abbreviations
        expansions = {
            "what's": "what is",
            "who's": "who is", 
            "where's": "where is",
            "how's": "how is",
            "that's": "that is",
            "it's": "it is",
            "i'm": "I am",
            "don't": "do not",
            "can't": "cannot",
            "won't": "will not",
        }
        
        question_lower = question.lower()
        for abbrev, expanded in expansions.items():
            if abbrev in question_lower:
                import re
                question = re.sub(abbrev, expanded, question, flags=re.IGNORECASE)
        
        return question.strip()
    
    def ask(self, question: str, use_memory: bool = True) -> str:
        """
        Ask a question and get an intelligent response.
        
        Args:
            question: User's question
            use_memory: Whether to use conversation context
            
        Returns:
            AI-generated response optimized for voice output
        """
        # Handle memory commands locally
        question_lower = question.lower().strip()
        
        # "Remember that..." command
        if question_lower.startswith("remember that") or question_lower.startswith("remember my"):
            fact = question[13:].strip() if question_lower.startswith("remember that") else question[11:].strip()
            if fact and self.long_term_memory:
                self.long_term_memory.remember(fact)
                return f"I'll remember that {fact}"
            return "I'll remember that."
        
        # "My name is..." command
        if "my name is" in question_lower:
            import re
            match = re.search(r"my name is (\w+)", question_lower)
            if match and self.long_term_memory:
                name = match.group(1).capitalize()
                self.long_term_memory.profile.set_name(name)
                return f"Nice to meet you, {name}. I'll remember your name."
        
        # "Call me..." command
        if question_lower.startswith("call me"):
            nickname = question[7:].strip()
            if nickname and self.long_term_memory:
                self.long_term_memory.profile.set_nickname(nickname)
                return f"Understood, I'll call you {nickname} from now on."
        
        # "What do you know about me" command
        if "what do you know about me" in question_lower or "what do you remember" in question_lower:
            if self.long_term_memory:
                facts = self.long_term_memory.get_all_facts()
                profile = self.long_term_memory.profile
                
                response_parts = []
                if profile.data.get("name"):
                    response_parts.append(f"Your name is {profile.data['name']}")
                if facts:
                    response_parts.append(f"I know: {'; '.join(facts[:5])}")
                
                if response_parts:
                    return ". ".join(response_parts) + "."
                return "I don't have much information about you yet. Tell me something to remember!"
            return "My memory system isn't available right now."
        
        # "Forget..." command
        if question_lower.startswith("forget"):
            what_to_forget = question[6:].strip()
            if what_to_forget and self.long_term_memory:
                result = self.long_term_memory.forget(what_to_forget)
                return f"I've forgotten information about {what_to_forget}."
            return "What would you like me to forget?"
        
        if not self.enabled:
            return self._fallback_response(question)
        
        # Preprocess the question
        processed_question = self._preprocess_question(question)
        
        try:
            # Build messages with context - now includes user profile from long-term memory
            messages = [{"role": "system", "content": self._get_system_prompt(processed_question)}]
            
            if use_memory:
                # Only include last 6 messages for context (3 exchanges)
                context = self.memory.get_context()[-6:]
                messages.extend(context)
            
            messages.append({"role": "user", "content": processed_question})
            
            # Make API request
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": 200,  # Allow slightly longer for complex answers
                "temperature": 0.5,  # Lower temperature for more consistent responses
                "top_p": 0.9,
                "stream": False
            }
            
            response = requests.post(
                self.GROQ_API_URL,
                headers=headers,
                json=payload,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                answer = data["choices"][0]["message"]["content"].strip()
                
                # Post-process the answer for voice output
                answer = self._postprocess_answer(answer)
                
                # Update short-term memory
                self.memory.add_message("user", question)
                self.memory.add_message("assistant", answer)
                
                # Store in long-term memory
                if self.long_term_memory:
                    try:
                        self.long_term_memory.store_conversation(question, answer)
                    except Exception as e:
                        print(f"[WARN] Could not store conversation: {e}")
                
                return answer
            else:
                print(f"[ERROR] Groq API error: {response.status_code}")
                return self._fallback_response(question)
                
        except requests.exceptions.Timeout:
            return "I'm taking too long to respond. Please try again."
        except Exception as e:
            print(f"[ERROR] LLM error: {e}")
            return self._fallback_response(question)
    
    def _postprocess_answer(self, answer: str) -> str:
        """Clean up the answer for better voice output."""
        # Remove markdown formatting
        answer = answer.replace("**", "").replace("*", "")
        answer = answer.replace("`", "").replace("#", "")
        
        # Remove bullet points and convert to flowing text
        lines = answer.split("\n")
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line.startswith("- ") or line.startswith("• "):
                line = line[2:]
            if line.startswith("* "):
                line = line[2:]
            if line and not line.startswith("---"):
                cleaned_lines.append(line)
        
        answer = " ".join(cleaned_lines)
        
        # Remove excessive whitespace
        answer = " ".join(answer.split())
        
        return answer
    
    def _fallback_response(self, question: str) -> str:
        """Provide a fallback response when LLM is unavailable."""
        question_lower = question.lower()
        
        # Basic Q&A fallbacks
        if "your name" in question_lower or "who are you" in question_lower:
            return "I'm Jarvis, your AI voice assistant."
        elif "how are you" in question_lower:
            return "I'm functioning optimally, thank you for asking."
        elif "thank" in question_lower:
            return "You're welcome! Is there anything else I can help with?"
        elif "hello" in question_lower or "hi" in question_lower:
            return "Hello! How can I assist you today?"
        else:
            return "I'd need my AI capabilities enabled to answer that properly. Please set up a GROQ_API_KEY."
    
    def clear_memory(self):
        """Clear conversation memory."""
        self.memory.clear()
        return "Conversation memory cleared."
    
    def get_memory_summary(self) -> str:
        """Get summary of current conversation."""
        return self.memory.get_summary()


# Quick test
if __name__ == "__main__":
    brain = LLMBrain()
    
    if brain.enabled:
        print("Testing LLM Brain...")
        response = brain.ask("Hello, who are you?")
        print(f"Response: {response}")
    else:
        print("LLM not enabled. Set GROQ_API_KEY to test.")
