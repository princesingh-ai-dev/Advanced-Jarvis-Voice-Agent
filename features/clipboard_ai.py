"""
Clipboard AI Assistant - Intelligent clipboard content processing.
Monitors clipboard and offers AI-powered actions like summarize, translate, explain code.
"""
import re
from typing import Optional, Callable
from core.command_parser import CommandResult

try:
    import pyperclip
    PYPERCLIP_AVAILABLE = True
except ImportError:
    PYPERCLIP_AVAILABLE = False
    print("[WARN] pyperclip not installed. Install with: pip install pyperclip")


class ClipboardService:
    """
    AI-powered clipboard assistant.
    
    Features:
    - Read clipboard content
    - Detect content type (text, code, URL, email)
    - Summarize, translate, explain using LLM
    """
    
    def __init__(self, llm_service=None):
        """
        Initialize clipboard service.
        
        Args:
            llm_service: LLM service instance for AI processing
        """
        self.llm = llm_service
        
        if not PYPERCLIP_AVAILABLE:
            print("[WARN] Clipboard features disabled - pyperclip not available")
    
    def set_llm(self, llm_service):
        """Set the LLM service for AI processing."""
        self.llm = llm_service
    
    def get_clipboard(self) -> Optional[str]:
        """Get current clipboard content."""
        if not PYPERCLIP_AVAILABLE:
            return None
        
        try:
            content = pyperclip.paste()
            return content if content else None
        except Exception as e:
            print(f"[WARN] Clipboard read error: {e}")
            return None
    
    def set_clipboard(self, text: str) -> bool:
        """Set clipboard content."""
        if not PYPERCLIP_AVAILABLE:
            return False
        
        try:
            pyperclip.copy(text)
            return True
        except Exception as e:
            print(f"[WARN] Clipboard write error: {e}")
            return False
    
    def detect_content_type(self, content: str) -> str:
        """
        Detect the type of clipboard content.
        
        Returns:
            One of: 'code', 'url', 'email', 'number', 'text'
        """
        if not content:
            return "empty"
        
        content = content.strip()
        
        # URL detection
        url_pattern = r'^https?://|^www\.'
        if re.match(url_pattern, content, re.IGNORECASE):
            return "url"
        
        # Email detection
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if re.match(email_pattern, content):
            return "email"
        
        # Phone number detection
        phone_pattern = r'^[\+]?[(]?[0-9]{3}[)]?[-\s\.]?[0-9]{3}[-\s\.]?[0-9]{4,6}$'
        if re.match(phone_pattern, content.replace(" ", "")):
            return "phone"
        
        # Code detection (common programming patterns)
        code_indicators = [
            r'def\s+\w+\s*\(',  # Python function
            r'function\s+\w+\s*\(',  # JavaScript function
            r'class\s+\w+',  # Class definition
            r'import\s+\w+',  # Import statement
            r'const\s+\w+\s*=',  # JS const
            r'let\s+\w+\s*=',  # JS let
            r'var\s+\w+\s*=',  # JS var
            r'\w+\s*=\s*\{',  # Object/dict assignment
            r'if\s*\(.+\)\s*\{',  # If with braces
            r'for\s*\(.+\)\s*\{',  # For loop
            r'while\s*\(.+\)',  # While loop
            r'return\s+',  # Return statement
            r'print\s*\(',  # Print function
            r'console\.log',  # Console log
            r'=>',  # Arrow function
            r'\}\s*else\s*\{',  # Else block
        ]
        
        for pattern in code_indicators:
            if re.search(pattern, content):
                return "code"
        
        # Check for significant whitespace/indentation (code-like)
        lines = content.split('\n')
        if len(lines) > 2:
            indented_lines = sum(1 for line in lines if line.startswith('    ') or line.startswith('\t'))
            if indented_lines > len(lines) / 3:
                return "code"
        
        # Math expression
        math_pattern = r'^[\d\s\+\-\*\/\(\)\.\=\^]+$'
        if re.match(math_pattern, content) and any(c in content for c in '+-*/^'):
            return "math"
        
        return "text"
    
    def _truncate_for_speech(self, text: str, max_words: int = 100) -> str:
        """Truncate text for speech output."""
        words = text.split()
        if len(words) <= max_words:
            return text
        return ' '.join(words[:max_words]) + "... (truncated for speech)"
    
    # === Command Handlers ===
    
    def handle_read_clipboard(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'what did I copy' command."""
        if not PYPERCLIP_AVAILABLE:
            return CommandResult(
                success=False,
                response="Clipboard access is not available. Please install pyperclip."
            )
        
        content = self.get_clipboard()
        
        if not content:
            return CommandResult(
                success=True,
                response="Your clipboard is empty."
            )
        
        content_type = self.detect_content_type(content)
        
        # Prepare response based on type
        if content_type == "code":
            preview = self._truncate_for_speech(content, 30)
            response = f"You copied some code: {preview}"
        elif content_type == "url":
            response = f"You copied a URL: {content}"
        elif content_type == "email":
            response = f"You copied an email address: {content}"
        elif content_type == "phone":
            response = f"You copied a phone number: {content}"
        elif content_type == "math":
            response = f"You copied a math expression: {content}"
        else:
            preview = self._truncate_for_speech(content, 50)
            response = f"You copied: {preview}"
        
        return CommandResult(
            success=True,
            response=response,
            data={"content": content, "type": content_type}
        )
    
    def handle_summarize(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'summarize clipboard' command."""
        content = self.get_clipboard()
        
        if not content:
            return CommandResult(
                success=False,
                response="Your clipboard is empty. Copy some text first."
            )
        
        if not self.llm:
            return CommandResult(
                success=False,
                response="AI processing not available."
            )
        
        # Use LLM to summarize
        prompt = f"Summarize this text in 2-3 sentences, keeping key points:\n\n{content[:2000]}"
        
        try:
            summary = self.llm.ask(prompt)
            return CommandResult(
                success=True,
                response=f"Summary: {summary}",
                data={"original_length": len(content), "summary": summary}
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not summarize: {str(e)}"
            )
    
    def handle_translate(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'translate clipboard' command."""
        content = self.get_clipboard()
        
        if not content:
            return CommandResult(
                success=False,
                response="Your clipboard is empty. Copy some text first."
            )
        
        if not self.llm:
            return CommandResult(
                success=False,
                response="AI processing not available."
            )
        
        # Detect target language from params
        target_lang = "English"
        if params:
            params_lower = params.lower()
            if "hindi" in params_lower:
                target_lang = "Hindi"
            elif "spanish" in params_lower:
                target_lang = "Spanish"
            elif "french" in params_lower:
                target_lang = "French"
            elif "german" in params_lower:
                target_lang = "German"
            elif "english" in params_lower:
                target_lang = "English"
        
        prompt = f"Translate this text to {target_lang}. Just provide the translation, nothing else:\n\n{content[:1500]}"
        
        try:
            translation = self.llm.ask(prompt)
            return CommandResult(
                success=True,
                response=f"Translation to {target_lang}: {translation}",
                data={"original": content, "translation": translation, "language": target_lang}
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not translate: {str(e)}"
            )
    
    def handle_explain(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'explain clipboard' command."""
        content = self.get_clipboard()
        
        if not content:
            return CommandResult(
                success=False,
                response="Your clipboard is empty. Copy some text first."
            )
        
        if not self.llm:
            return CommandResult(
                success=False,
                response="AI processing not available."
            )
        
        content_type = self.detect_content_type(content)
        
        if content_type == "code":
            prompt = f"Explain this code in simple terms. What does it do? Be concise (2-3 sentences):\n\n{content[:2000]}"
        elif content_type == "url":
            prompt = f"What is this URL about? Describe it briefly:\n\n{content}"
        else:
            prompt = f"Explain this in simple terms. Be concise (2-3 sentences):\n\n{content[:2000]}"
        
        try:
            explanation = self.llm.ask(prompt)
            return CommandResult(
                success=True,
                response=f"Explanation: {explanation}",
                data={"content_type": content_type, "explanation": explanation}
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not explain: {str(e)}"
            )
    
    def handle_fix_code(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'fix clipboard code' command."""
        content = self.get_clipboard()
        
        if not content:
            return CommandResult(
                success=False,
                response="Your clipboard is empty. Copy some code first."
            )
        
        if not self.llm:
            return CommandResult(
                success=False,
                response="AI processing not available."
            )
        
        content_type = self.detect_content_type(content)
        
        if content_type != "code":
            return CommandResult(
                success=False,
                response="The clipboard doesn't appear to contain code. Copy some code and try again."
            )
        
        prompt = f"""Review this code and identify any bugs or improvements. 
Be concise - just mention the main issues and fixes in 2-3 sentences:

{content[:2500]}"""
        
        try:
            fix_suggestion = self.llm.ask(prompt)
            return CommandResult(
                success=True,
                response=f"Code review: {fix_suggestion}",
                data={"original": content, "suggestion": fix_suggestion}
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not analyze code: {str(e)}"
            )


# Quick test
if __name__ == "__main__":
    service = ClipboardService()
    
    print("=== Clipboard AI Test ===")
    
    # Test clipboard read
    result = service.handle_read_clipboard()
    print(f"Read: {result.response}")
    
    # Test content detection
    test_contents = [
        "def hello():\n    print('world')",
        "https://github.com",
        "user@email.com",
        "+1 234 567 8900",
        "The quick brown fox jumps over the lazy dog",
        "5 + 3 * 2 = 11"
    ]
    
    print("\n=== Content Detection ===")
    for content in test_contents:
        content_type = service.detect_content_type(content)
        print(f"{content_type}: {content[:40]}")
