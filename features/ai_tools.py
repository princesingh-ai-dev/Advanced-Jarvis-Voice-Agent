"""
AI Tools Service - Information about trending AI tools
"""
import requests
from bs4 import BeautifulSoup
from core.command_parser import CommandResult


class AIToolsService:
    """Provide information about trending AI tools."""
    
    # Curated list of top AI tools (updated as of 2024)
    TOP_AI_TOOLS = [
        {
            "name": "ChatGPT",
            "category": "Conversational AI",
            "description": "OpenAI's powerful language model for conversation and content generation"
        },
        {
            "name": "Claude",
            "category": "Conversational AI", 
            "description": "Anthropic's AI assistant known for safety and helpfulness"
        },
        {
            "name": "Gemini",
            "category": "Multimodal AI",
            "description": "Google's advanced AI model with text, image, and code capabilities"
        },
        {
            "name": "Midjourney",
            "category": "Image Generation",
            "description": "AI art generator creating stunning images from text prompts"
        },
        {
            "name": "DALL-E 3",
            "category": "Image Generation",
            "description": "OpenAI's latest text-to-image generator with high accuracy"
        },
        {
            "name": "Stable Diffusion",
            "category": "Image Generation",
            "description": "Open-source AI image generator you can run locally"
        },
        {
            "name": "GitHub Copilot",
            "category": "Code Assistant",
            "description": "AI pair programmer that helps write code faster"
        },
        {
            "name": "Cursor",
            "category": "Code Assistant",
            "description": "AI-powered code editor with intelligent completions"
        },
        {
            "name": "Perplexity AI",
            "category": "Search & Research",
            "description": "AI-powered search engine with cited sources"
        },
        {
            "name": "Eleven Labs",
            "category": "Voice AI",
            "description": "AI voice generation and cloning platform"
        },
    ]
    
    def __init__(self):
        """Initialize AI tools service."""
        pass
    
    def get_trending_tools(self, params: str = "", full_text: str = "") -> CommandResult:
        """
        Get information about trending AI tools.
        
        Args:
            params: Optional category filter
            full_text: Full command text
            
        Returns:
            CommandResult with AI tools information
        """
        category = self._extract_category(params, full_text)
        
        # Filter by category if specified
        if category:
            tools = [t for t in self.TOP_AI_TOOLS if category.lower() in t["category"].lower()]
            if not tools:
                tools = self.TOP_AI_TOOLS[:5]
                category = None
        else:
            tools = self.TOP_AI_TOOLS[:5]
        
        # Format response
        tool_descriptions = []
        for i, tool in enumerate(tools, 1):
            tool_descriptions.append(
                f"{i}. {tool['name']} for {tool['category']}: {tool['description']}"
            )
        
        category_text = f" for {category}" if category else ""
        intro = f"Here are the top trending AI tools{category_text}: "
        
        response = intro + " ... ".join(tool_descriptions)
        
        return CommandResult(
            success=True,
            response=response,
            data=tools
        )
    
    def _extract_category(self, params: str, full_text: str) -> str:
        """Extract category from command."""
        text = (params + " " + full_text).lower()
        
        categories = {
            "image": ["image", "art", "picture", "photo", "visual"],
            "code": ["code", "coding", "programming", "developer"],
            "voice": ["voice", "audio", "speech", "sound"],
            "chat": ["chat", "conversation", "assistant", "language"],
            "search": ["search", "research", "find"],
        }
        
        for category, keywords in categories.items():
            for keyword in keywords:
                if keyword in text:
                    return category
        
        return None
    
    def search_tool(self, tool_name: str) -> CommandResult:
        """
        Get information about a specific AI tool.
        
        Args:
            tool_name: Name of the tool to search for
            
        Returns:
            CommandResult with tool information
        """
        tool_name_lower = tool_name.lower()
        
        for tool in self.TOP_AI_TOOLS:
            if tool_name_lower in tool["name"].lower():
                response = f"{tool['name']} is a {tool['category']} tool. {tool['description']}."
                return CommandResult(
                    success=True,
                    response=response,
                    data=tool
                )
        
        return CommandResult(
            success=False,
            response=f"I don't have information about {tool_name}. Would you like me to tell you about the top trending AI tools instead?"
        )


# Quick test
if __name__ == "__main__":
    service = AIToolsService()
    
    print("=== All Tools ===")
    result = service.get_trending_tools()
    print(result.response)
    
    print("\n=== Image Tools ===")
    result = service.get_trending_tools("image", "trending ai tools for image generation")
    print(result.response)
