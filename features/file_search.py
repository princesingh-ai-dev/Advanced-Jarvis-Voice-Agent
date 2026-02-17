"""
File Search Service - Voice-controlled file search and open.
Find files on your computer by name, type, or date.
"""
import os
import subprocess
import time
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from core.command_parser import CommandResult


class FileSearchService:
    """
    Search and open files using voice commands.
    
    Features:
    - Search by filename pattern
    - Search by file extension/type
    - Search recent files
    - Open files with default application
    """
    
    # Common file type mappings
    FILE_TYPES = {
        "document": [".doc", ".docx", ".odt", ".rtf", ".txt"],
        "pdf": [".pdf"],
        "image": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"],
        "video": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv"],
        "audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
        "code": [".py", ".js", ".html", ".css", ".java", ".cpp", ".c", ".h"],
        "python": [".py"],
        "spreadsheet": [".xls", ".xlsx", ".csv", ".ods"],
        "presentation": [".ppt", ".pptx", ".odp"],
        "archive": [".zip", ".rar", ".7z", ".tar", ".gz"],
    }
    
    # Common search locations (in order of priority)
    SEARCH_LOCATIONS = [
        Path.home() / "Desktop",
        Path.home() / "Documents",
        Path.home() / "Downloads",
        Path.home(),
    ]
    
    def __init__(self, max_results: int = 10, max_depth: int = 5):
        """
        Initialize file search service.
        
        Args:
            max_results: Maximum number of results to return
            max_depth: Maximum folder depth to search
        """
        self.max_results = max_results
        self.max_depth = max_depth
        self.last_results: List[Path] = []
    
    def _get_extensions(self, file_type: str) -> List[str]:
        """Get extensions for a file type."""
        file_type = file_type.lower().strip()
        
        # Direct extension (e.g., "py" or ".py")
        if file_type.startswith("."):
            return [file_type]
        if len(file_type) <= 5 and file_type.isalnum():
            return [f".{file_type}"]
        
        # Type name lookup
        return self.FILE_TYPES.get(file_type, [])
    
    def search_by_name(self, pattern: str, location: Optional[Path] = None, 
                       max_results: int = None) -> List[Path]:
        """
        Search for files matching a name pattern.
        
        Args:
            pattern: Filename pattern to search (case-insensitive)
            location: Folder to search in (defaults to common locations)
            max_results: Max results to return
            
        Returns:
            List of matching file paths
        """
        if max_results is None:
            max_results = self.max_results
        
        pattern_lower = pattern.lower()
        results = []
        
        # Determine search locations
        if location and location.exists():
            locations = [location]
        else:
            locations = [loc for loc in self.SEARCH_LOCATIONS if loc.exists()]
        
        for loc in locations:
            if len(results) >= max_results:
                break
            
            try:
                for item in self._walk_limited(loc, self.max_depth):
                    if pattern_lower in item.name.lower():
                        results.append(item)
                        if len(results) >= max_results:
                            break
            except PermissionError:
                continue
        
        self.last_results = results
        return results
    
    def search_by_type(self, file_type: str, location: Optional[Path] = None,
                       max_results: int = None) -> List[Path]:
        """
        Search for files by type/extension.
        
        Args:
            file_type: Type name (pdf, image, code) or extension (.py)
            location: Folder to search in
            max_results: Max results to return
            
        Returns:
            List of matching file paths
        """
        if max_results is None:
            max_results = self.max_results
        
        extensions = self._get_extensions(file_type)
        if not extensions:
            extensions = [f".{file_type}"]
        
        results = []
        
        # Determine search locations
        if location and location.exists():
            locations = [location]
        else:
            locations = [loc for loc in self.SEARCH_LOCATIONS if loc.exists()]
        
        for loc in locations:
            if len(results) >= max_results:
                break
            
            try:
                for item in self._walk_limited(loc, self.max_depth):
                    if item.is_file() and item.suffix.lower() in extensions:
                        results.append(item)
                        if len(results) >= max_results:
                            break
            except PermissionError:
                continue
        
        self.last_results = results
        return results
    
    def search_recent(self, days: int = 1, max_results: int = None) -> List[Path]:
        """
        Search for recently modified files.
        
        Args:
            days: Number of days to look back
            max_results: Max results to return
            
        Returns:
            List of recently modified files
        """
        if max_results is None:
            max_results = self.max_results
        
        cutoff_time = time.time() - (days * 86400)
        results = []
        
        for loc in self.SEARCH_LOCATIONS:
            if not loc.exists():
                continue
            if len(results) >= max_results:
                break
            
            try:
                for item in self._walk_limited(loc, 3):  # Shallow search for recent
                    if item.is_file():
                        try:
                            if item.stat().st_mtime >= cutoff_time:
                                results.append(item)
                                if len(results) >= max_results:
                                    break
                        except (OSError, PermissionError):
                            continue
            except PermissionError:
                continue
        
        # Sort by modification time (newest first)
        results.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        self.last_results = results[:max_results]
        return self.last_results
    
    def _walk_limited(self, path: Path, max_depth: int) -> List[Path]:
        """Walk directory with depth limit."""
        results = []
        
        def walk(current: Path, depth: int):
            if depth > max_depth:
                return
            
            try:
                for item in current.iterdir():
                    results.append(item)
                    if item.is_dir() and not item.name.startswith('.'):
                        walk(item, depth + 1)
            except (PermissionError, OSError):
                pass
        
        walk(path, 0)
        return results
    
    def open_file(self, path: Path) -> bool:
        """
        Open file with default application.
        
        Args:
            path: Path to file
            
        Returns:
            True if opened successfully
        """
        try:
            if not path.exists():
                return False
            
            # Windows
            if os.name == 'nt':
                os.startfile(str(path))
            # macOS
            elif os.name == 'posix' and 'darwin' in os.uname().sysname.lower():
                subprocess.run(['open', str(path)])
            # Linux
            else:
                subprocess.run(['xdg-open', str(path)])
            
            return True
        except Exception as e:
            print(f"[ERROR] Could not open file: {e}")
            return False
    
    def _format_results(self, results: List[Path], limit: int = 5) -> str:
        """Format search results for voice output."""
        if not results:
            return "No files found."
        
        count = len(results)
        shown = results[:limit]
        
        lines = []
        for i, path in enumerate(shown, 1):
            name = path.name
            folder = path.parent.name
            lines.append(f"{i}. {name} in {folder}")
        
        response = f"Found {count} files. " + "; ".join(lines)
        
        if count > limit:
            response += f". And {count - limit} more."
        
        return response
    
    # === Command Handlers ===
    
    def handle_find_file(self, params: str, full_text: str) -> CommandResult:
        """Handle 'find [filename]' command."""
        if not params:
            return CommandResult(
                success=False,
                response="What file would you like me to find? Say 'find' followed by a filename."
            )
        
        # Check if searching by type
        params_lower = params.lower().strip()
        
        # Handle "find PDF files", "find python files", etc.
        for type_name in self.FILE_TYPES.keys():
            if type_name in params_lower or f"{type_name} file" in params_lower:
                results = self.search_by_type(type_name)
                response = self._format_results(results)
                return CommandResult(
                    success=True,
                    response=response,
                    data={"type": "type_search", "query": type_name, "count": len(results)}
                )
        
        # Regular name search
        results = self.search_by_name(params)
        response = self._format_results(results)
        
        return CommandResult(
            success=True,
            response=response,
            data={"type": "name_search", "query": params, "count": len(results)}
        )
    
    def handle_find_recent(self, params: str, full_text: str) -> CommandResult:
        """Handle 'find recent files' command."""
        # Parse days from params
        days = 1
        params_lower = params.lower() if params else ""
        
        if "week" in params_lower:
            days = 7
        elif "month" in params_lower:
            days = 30
        elif "yesterday" in params_lower:
            days = 2
        
        results = self.search_recent(days=days)
        response = self._format_results(results)
        
        return CommandResult(
            success=True,
            response=f"Recent files from the last {days} day(s): {response}",
            data={"type": "recent_search", "days": days, "count": len(results)}
        )
    
    def handle_open_file(self, params: str, full_text: str) -> CommandResult:
        """Handle 'open file [name]' command."""
        if not params:
            # Try to open first from last results
            if self.last_results:
                path = self.last_results[0]
                if self.open_file(path):
                    return CommandResult(
                        success=True,
                        response=f"Opening {path.name}"
                    )
            return CommandResult(
                success=False,
                response="Which file should I open? Say 'find' first to search, then 'open file'."
            )
        
        # Check if it's a number reference
        params_stripped = params.strip()
        if params_stripped.isdigit():
            idx = int(params_stripped) - 1
            if 0 <= idx < len(self.last_results):
                path = self.last_results[idx]
                if self.open_file(path):
                    return CommandResult(
                        success=True,
                        response=f"Opening {path.name}"
                    )
                return CommandResult(success=False, response="Could not open the file.")
        
        # Search and open first match
        results = self.search_by_name(params, max_results=1)
        if results:
            path = results[0]
            if self.open_file(path):
                return CommandResult(
                    success=True,
                    response=f"Opening {path.name}"
                )
            return CommandResult(success=False, response="Could not open the file.")
        
        return CommandResult(
            success=False,
            response=f"Could not find a file matching '{params}'."
        )


# Quick test
if __name__ == "__main__":
    service = FileSearchService()
    
    print("=== File Search Test ===")
    
    # Test name search
    print("\n1. Search by name (python):")
    results = service.search_by_name("python", max_results=3)
    for r in results:
        print(f"   - {r}")
    
    # Test type search
    print("\n2. Search by type (pdf):")
    results = service.search_by_type("pdf", max_results=3)
    for r in results:
        print(f"   - {r}")
    
    # Test recent search
    print("\n3. Recent files:")
    results = service.search_recent(days=1, max_results=3)
    for r in results:
        print(f"   - {r}")
    
    print("\nSUCCESS!")
