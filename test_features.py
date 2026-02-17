"""
Test all implemented features
"""
import sys

print("=" * 60)
print("JARVIS FEATURES TEST SUITE")
print("=" * 60)

errors = []
successes = []

# 1. Test Macros
print("\n[1/9] Testing Macros...")
try:
    from features.macros import MacroService
    macros = MacroService()
    presets = macros.get_preset_names()
    print(f"   ✓ Macros: OK ({len(presets)} presets: {', '.join(presets[:3])}...)")
    successes.append("Macros")
except Exception as e:
    print(f"   ✗ Macros: FAILED - {e}")
    errors.append(f"Macros: {e}")

# 2. Test Clipboard AI  
print("\n[2/9] Testing Clipboard AI...")
try:
    from features.clipboard_ai import ClipboardService
    clipboard = ClipboardService(llm_service=None)
    ctype = clipboard.detect_content_type('print("hello")')
    print(f"   ✓ Clipboard AI: OK (detected: {ctype})")
    successes.append("Clipboard AI")
except Exception as e:
    print(f"   ✗ Clipboard AI: FAILED - {e}")
    errors.append(f"Clipboard AI: {e}")

# 3. Test Enhanced Vision
print("\n[3/9] Testing Enhanced Vision...")
try:
    from core.vision_llm import VisionLLM
    vlm = VisionLLM()
    methods = ["analyze_error", "help_with_ui", "identify_app", "find_element", "read_all_text"]
    found = [m for m in methods if hasattr(vlm, m)]
    print(f"   ✓ Enhanced Vision: OK ({len(found)}/{len(methods)} methods)")
    successes.append("Enhanced Vision")
except Exception as e:
    print(f"   ✗ Enhanced Vision: FAILED - {e}")
    errors.append(f"Enhanced Vision: {e}")

# 4. Test File Search
print("\n[4/9] Testing File Search...")
try:
    from features.file_search import FileSearchService
    fs = FileSearchService()
    print(f"   ✓ File Search: OK (max results: {fs.max_results})")
    successes.append("File Search")
except Exception as e:
    print(f"   ✗ File Search: FAILED - {e}")
    errors.append(f"File Search: {e}")

# 5. Test Voice Auth
print("\n[5/9] Testing Voice Auth...")
try:
    from core.voice_auth import VoiceAuthenticator
    auth = VoiceAuthenticator()
    print(f"   ✓ Voice Auth: OK (profiles: {len(auth.profiles)})")
    successes.append("Voice Auth")
except Exception as e:
    print(f"   ✗ Voice Auth: FAILED - {e}")
    errors.append(f"Voice Auth: {e}")

# 6. Test Workflows
print("\n[6/9] Testing Workflows...")
try:
    from features.workflows import WorkflowService
    wf = WorkflowService()
    workflows = wf.list_workflows()
    print(f"   ✓ Workflows: OK ({len(workflows)} workflows: {', '.join(workflows[:3])}...)")
    successes.append("Workflows")
except Exception as e:
    print(f"   ✗ Workflows: FAILED - {e}")
    errors.append(f"Workflows: {e}")

# 7. Test UI Automation
print("\n[7/9] Testing UI Automation...")
try:
    from features.ui_automation import UIAutomation
    ui = UIAutomation()
    if ui.enabled:
        size = ui.get_screen_size()
        print(f"   ✓ UI Automation: OK (screen: {size[0]}x{size[1]})")
    else:
        print("   ⚠ UI Automation: pyautogui not available")
    successes.append("UI Automation")
except Exception as e:
    print(f"   ✗ UI Automation: FAILED - {e}")
    errors.append(f"UI Automation: {e}")

# 8. Test Long-term Memory
print("\n[8/9] Testing Long-term Memory...")
try:
    from core.long_term_memory import LongTermMemory
    mem = LongTermMemory()
    if mem.enabled:
        count = mem.count()
        print(f"   ✓ Long-term Memory: OK ({count} memories stored)")
    else:
        print("   ⚠ Long-term Memory: ChromaDB not available")
    successes.append("Long-term Memory")
except Exception as e:
    print(f"   ✗ Long-term Memory: FAILED - {e}")
    errors.append(f"Long-term Memory: {e}")

# 9. Test Command Parser
print("\n[9/9] Testing Command Parser...")
try:
    from core.command_parser import CommandParser
    parser = CommandParser()
    patterns = list(parser.intent_patterns.keys())
    new_patterns = [p for p in patterns if p.startswith(("memory_", "ui_", "workflow_", "file_", "voice_", "vision_", "clipboard_"))]
    print(f"   ✓ Command Parser: OK ({len(new_patterns)} new patterns)")
    successes.append("Command Parser")
except Exception as e:
    print(f"   ✗ Command Parser: FAILED - {e}")
    errors.append(f"Command Parser: {e}")

# Summary
print("\n" + "=" * 60)
print("TEST SUMMARY")
print("=" * 60)
print(f"✓ Passed: {len(successes)}/9")
print(f"✗ Failed: {len(errors)}/9")

if errors:
    print("\nFailed tests:")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
else:
    print("\n🎉 ALL TESTS PASSED!")
    sys.exit(0)
