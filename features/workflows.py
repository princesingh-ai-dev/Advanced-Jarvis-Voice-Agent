"""
Workflow Service - Advanced task chaining with triggers and conditions.
Create multi-step automations that execute sequentially or conditionally.
"""
import os
import json
import re
import threading
import time
from pathlib import Path
from typing import Optional, Dict, List, Callable, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from core.command_parser import CommandResult


@dataclass
class WorkflowStep:
    """A single step in a workflow."""
    type: str  # 'command', 'speak', 'wait', 'condition', 'open_app'
    params: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "WorkflowStep":
        return cls(type=data.get("type", "command"), params=data.get("params", {}))


@dataclass
class Workflow:
    """A complete workflow with steps and metadata."""
    name: str
    steps: List[WorkflowStep]
    trigger: str = ""  # Voice trigger phrase
    description: str = ""
    created_at: str = ""
    is_preset: bool = False
    schedule: Optional[str] = None  # Cron-like or time string
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "steps": [s.to_dict() for s in self.steps],
            "trigger": self.trigger,
            "description": self.description,
            "created_at": self.created_at,
            "is_preset": self.is_preset,
            "schedule": self.schedule
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "Workflow":
        steps = [WorkflowStep.from_dict(s) for s in data.get("steps", [])]
        return cls(
            name=data.get("name", ""),
            steps=steps,
            trigger=data.get("trigger", ""),
            description=data.get("description", ""),
            created_at=data.get("created_at", ""),
            is_preset=data.get("is_preset", False),
            schedule=data.get("schedule")
        )


class WorkflowService:
    """
    Advanced workflow automation service.
    
    Features:
    - Multi-step workflows with sequential execution
    - Voice and time-based triggers
    - Conditional logic (if/else)
    - Built-in preset workflows
    - Persistent storage
    """
    
    def __init__(self, storage_path: str = None):
        """
        Initialize workflow service.
        
        Args:
            storage_path: Path to store workflows
        """
        if storage_path is None:
            project_root = Path(__file__).parent.parent
            storage_path = project_root / "memory_data" / "workflows.json"
        
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.workflows: Dict[str, Workflow] = {}
        self.command_executor: Optional[Callable] = None
        self.speak_callback: Optional[Callable] = None
        
        # Building mode
        self.is_building = False
        self.building_name = ""
        self.building_steps: List[WorkflowStep] = []
        
        # Scheduler
        self.scheduler_running = False
        self.scheduler_thread: Optional[threading.Thread] = None
        
        self._init_presets()
        self._load_workflows()
        
        print(f"[OK] Workflows: Loaded {len(self.workflows)} workflow(s)")
    
    def _init_presets(self):
        """Initialize built-in preset workflows."""
        presets = [
            Workflow(
                name="morning routine",
                trigger="start my morning",
                description="Weather, news, and reminders to start your day",
                steps=[
                    WorkflowStep("speak", {"text": "Good morning! Let me get you started."}),
                    WorkflowStep("command", {"cmd": "weather"}),
                    WorkflowStep("wait", {"seconds": 1}),
                    WorkflowStep("command", {"cmd": "news"}),
                    WorkflowStep("wait", {"seconds": 1}),
                    WorkflowStep("command", {"cmd": "list reminders"}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
            Workflow(
                name="work mode",
                trigger="activate work mode",
                description="Open work apps and set focus environment",
                steps=[
                    WorkflowStep("speak", {"text": "Activating work mode."}),
                    WorkflowStep("command", {"cmd": "open chrome"}),
                    WorkflowStep("wait", {"seconds": 2}),
                    WorkflowStep("command", {"cmd": "open vs code"}),
                    WorkflowStep("command", {"cmd": "set volume to 30"}),
                    WorkflowStep("speak", {"text": "Work environment ready. Let's be productive!"}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
            Workflow(
                name="sleep mode",
                trigger="activate sleep mode",
                description="Prepare system for sleep",
                steps=[
                    WorkflowStep("speak", {"text": "Preparing sleep mode."}),
                    WorkflowStep("command", {"cmd": "set brightness to 20"}),
                    WorkflowStep("command", {"cmd": "mute"}),
                    WorkflowStep("speak", {"text": "Goodnight! Sleep well."}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
            Workflow(
                name="system check",
                trigger="run system check",
                description="Check battery, system info, and alerts",
                steps=[
                    WorkflowStep("speak", {"text": "Running system diagnostics."}),
                    WorkflowStep("command", {"cmd": "battery status"}),
                    WorkflowStep("wait", {"seconds": 1}),
                    WorkflowStep("command", {"cmd": "system info"}),
                    WorkflowStep("wait", {"seconds": 1}),
                    WorkflowStep("command", {"cmd": "check alerts"}),
                    WorkflowStep("speak", {"text": "System check complete."}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
            Workflow(
                name="meeting prep",
                trigger="prepare for meeting",
                description="Prepare for an upcoming meeting",
                steps=[
                    WorkflowStep("speak", {"text": "Preparing for your meeting."}),
                    WorkflowStep("command", {"cmd": "mute"}),
                    WorkflowStep("command", {"cmd": "set volume to 50"}),
                    WorkflowStep("speak", {"text": "Meeting mode activated. Good luck!"}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
            Workflow(
                name="end my day",
                trigger="run end my day",
                description="End your work day - optimize memory, close apps and say goodnight",
                steps=[
                    WorkflowStep("speak", {"text": "Ending your day. Let me clean up and optimize memory."}),
                    WorkflowStep("command", {"cmd": "open wise memory optimizer"}),
                    WorkflowStep("wait", {"seconds": 3}),
                    WorkflowStep("speak", {"text": "Optimizing memory. Please wait."}),
                    WorkflowStep("command", {"cmd": "click optimize button"}),
                    WorkflowStep("wait", {"seconds": 10}),
                    WorkflowStep("speak", {"text": "Memory optimized."}),
                    WorkflowStep("command", {"cmd": "close wise memory optimizer"}),
                    WorkflowStep("wait", {"seconds": 2}),
                    WorkflowStep("command", {"cmd": "close all apps"}),
                    WorkflowStep("wait", {"seconds": 2}),
                    WorkflowStep("speak", {"text": "Goodnight! See you tomorrow."}),
                ],
                is_preset=True,
                created_at=datetime.now().isoformat()
            ),
        ]
        
        for preset in presets:
            self.workflows[preset.name] = preset
    
    def _load_workflows(self):
        """Load user workflows from storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, "r") as f:
                    data = json.load(f)
                    for name, workflow_data in data.items():
                        if name not in self.workflows:  # Don't override presets
                            self.workflows[name] = Workflow.from_dict(workflow_data)
            except Exception as e:
                print(f"[WARN] Could not load workflows: {e}")
    
    def _save_workflows(self):
        """Save user workflows to storage."""
        try:
            # Only save non-preset workflows
            user_workflows = {
                name: w.to_dict() 
                for name, w in self.workflows.items() 
                if not w.is_preset
            }
            with open(self.storage_path, "w") as f:
                json.dump(user_workflows, f, indent=2)
        except Exception as e:
            print(f"[WARN] Could not save workflows: {e}")
    
    def set_executor(self, executor: Callable):
        """Set the command executor function."""
        self.command_executor = executor
    
    def set_speak_callback(self, callback: Callable):
        """Set the speak callback function."""
        self.speak_callback = callback
    
    def _speak(self, text: str):
        """Speak text using callback or print."""
        if self.speak_callback:
            self.speak_callback(text)
        else:
            print(f"[SPEAK] {text}")
    
    def _execute_step(self, step: WorkflowStep) -> bool:
        """
        Execute a single workflow step.
        
        Returns:
            True if step succeeded
        """
        try:
            if step.type == "command":
                cmd = step.params.get("cmd", "")
                if self.command_executor and cmd:
                    result = self.command_executor(cmd)
                    return result.success if hasattr(result, 'success') else True
                return False
            
            elif step.type == "speak":
                text = step.params.get("text", "")
                if text:
                    self._speak(text)
                return True
            
            elif step.type == "wait":
                seconds = step.params.get("seconds", 1)
                time.sleep(seconds)
                return True
            
            elif step.type == "open_app":
                app = step.params.get("app", "")
                if self.command_executor and app:
                    return self.command_executor(f"open {app}").success
                return False
            
            elif step.type == "condition":
                # Simple condition handling
                condition = step.params.get("if", "")
                then_step = step.params.get("then", {})
                else_step = step.params.get("else", {})
                
                # Evaluate condition
                condition_met = self._evaluate_condition(condition)
                
                if condition_met and then_step:
                    return self._execute_step(WorkflowStep.from_dict(then_step))
                elif not condition_met and else_step:
                    return self._execute_step(WorkflowStep.from_dict(else_step))
                return True
            
            else:
                print(f"[WARN] Unknown step type: {step.type}")
                return False
                
        except Exception as e:
            print(f"[ERROR] Step execution failed: {e}")
            return False
    
    def _evaluate_condition(self, condition: str) -> bool:
        """Evaluate a condition string."""
        condition = condition.lower().strip()
        
        # Time-based conditions
        hour = datetime.now().hour
        if condition == "is_morning":
            return 5 <= hour < 12
        elif condition == "is_afternoon":
            return 12 <= hour < 17
        elif condition == "is_evening":
            return 17 <= hour < 21
        elif condition == "is_night":
            return hour >= 21 or hour < 5
        
        # Default to true for unknown conditions
        return True
    
    def run_workflow(self, name: str) -> tuple[bool, str]:
        """
        Execute a workflow by name.
        
        Args:
            name: Workflow name
            
        Returns:
            Tuple of (success, message)
        """
        name_lower = name.lower().strip()
        
        # Find workflow
        workflow = None
        for wf_name, wf in self.workflows.items():
            if wf_name.lower() == name_lower or wf.trigger.lower() == name_lower:
                workflow = wf
                break
        
        if not workflow:
            return False, f"Workflow '{name}' not found."
        
        print(f"[*] Running workflow: {workflow.name}")
        
        # Execute steps
        success_count = 0
        for i, step in enumerate(workflow.steps):
            print(f"[*] Step {i+1}/{len(workflow.steps)}: {step.type}")
            if self._execute_step(step):
                success_count += 1
        
        total = len(workflow.steps)
        if success_count == total:
            return True, f"Workflow '{workflow.name}' completed successfully."
        else:
            return True, f"Workflow '{workflow.name}' completed with {success_count}/{total} steps."
    
    def create_workflow(self, name: str, steps: List[WorkflowStep], 
                        trigger: str = "", description: str = "") -> Workflow:
        """Create a new workflow."""
        workflow = Workflow(
            name=name,
            steps=steps,
            trigger=trigger or f"run {name}",
            description=description,
            created_at=datetime.now().isoformat(),
            is_preset=False
        )
        
        self.workflows[name] = workflow
        self._save_workflows()
        return workflow
    
    def delete_workflow(self, name: str) -> bool:
        """Delete a workflow by name."""
        name_lower = name.lower().strip()
        
        for wf_name in list(self.workflows.keys()):
            if wf_name.lower() == name_lower:
                if self.workflows[wf_name].is_preset:
                    return False  # Can't delete presets
                del self.workflows[wf_name]
                self._save_workflows()
                return True
        return False
    
    def list_workflows(self) -> List[str]:
        """Get list of all workflow names."""
        return list(self.workflows.keys())
    
    # === Building Mode ===
    
    def start_building(self, name: str):
        """Start building a new workflow."""
        self.is_building = True
        self.building_name = name.strip()
        self.building_steps = []
    
    def add_building_step(self, step: WorkflowStep) -> int:
        """Add a step during building mode."""
        if not self.is_building:
            return 0
        self.building_steps.append(step)
        return len(self.building_steps)
    
    def finish_building(self) -> Optional[Workflow]:
        """Complete building and save workflow."""
        if not self.is_building or not self.building_steps:
            self.is_building = False
            return None
        
        workflow = self.create_workflow(
            name=self.building_name,
            steps=self.building_steps,
            trigger=f"run {self.building_name}"
        )
        
        self.is_building = False
        self.building_name = ""
        self.building_steps = []
        
        return workflow
    
    def cancel_building(self):
        """Cancel workflow building."""
        self.is_building = False
        self.building_name = ""
        self.building_steps = []
    
    def parse_step_from_text(self, text: str) -> Optional[WorkflowStep]:
        """Parse a voice command into a workflow step."""
        text_lower = text.lower().strip()
        
        # Speak/Say commands
        if text_lower.startswith("say ") or text_lower.startswith("speak "):
            speech_text = text[text.find(" ")+1:].strip()
            return WorkflowStep("speak", {"text": speech_text})
        
        # Wait commands
        wait_match = re.search(r"wait (\d+) second", text_lower)
        if wait_match:
            return WorkflowStep("wait", {"seconds": int(wait_match.group(1))})
        
        # Open app commands
        if text_lower.startswith("open "):
            app = text[5:].strip()
            return WorkflowStep("open_app", {"app": app})
        
        # Default: treat as command
        return WorkflowStep("command", {"cmd": text})
    
    # === Command Handlers ===
    
    def handle_create_workflow(self, params: str, full_text: str) -> CommandResult:
        """Handle 'create workflow [name]' command."""
        name = params.strip() if params else ""
        
        if not name:
            return CommandResult(
                success=False,
                response="What should I call this workflow? Say 'create workflow' followed by a name."
            )
        
        if name.lower() in [w.lower() for w in self.workflows.keys()]:
            return CommandResult(
                success=False,
                response=f"A workflow named '{name}' already exists. Choose a different name."
            )
        
        self.start_building(name)
        
        return CommandResult(
            success=True,
            response=f"Creating workflow '{name}'. Tell me the steps. "
                     "Say commands like 'open chrome', 'say hello', or 'wait 2 seconds'. "
                     "Say 'done' when finished.",
            data={"action": "building_started", "name": name}
        )
    
    def handle_add_step(self, params: str, full_text: str) -> CommandResult:
        """Handle adding a step during building mode."""
        if not self.is_building:
            return CommandResult(
                success=False,
                response="No workflow being created. Say 'create workflow [name]' first."
            )
        
        # Check for finish command
        if params.lower().strip() in ["done", "finish", "save", "complete"]:
            return self.handle_finish_workflow("", "")
        
        # Check for cancel
        if params.lower().strip() in ["cancel", "abort", "stop"]:
            self.cancel_building()
            return CommandResult(
                success=True,
                response="Workflow creation cancelled."
            )
        
        # Parse the step
        step = self.parse_step_from_text(params)
        if step:
            count = self.add_building_step(step)
            return CommandResult(
                success=True,
                response=f"Step {count} added: {step.type}. What's next? Say 'done' when finished."
            )
        
        return CommandResult(
            success=False,
            response="I couldn't understand that step. Try 'open chrome', 'say hello', or 'wait 3 seconds'."
        )
    
    def handle_finish_workflow(self, params: str, full_text: str) -> CommandResult:
        """Handle finishing workflow creation."""
        if not self.is_building:
            return CommandResult(
                success=False,
                response="No workflow being created."
            )
        
        workflow = self.finish_building()
        if workflow:
            return CommandResult(
                success=True,
                response=f"Workflow '{workflow.name}' saved with {len(workflow.steps)} steps. "
                         f"Say 'run {workflow.name}' to execute it.",
                data={"workflow": workflow.name, "steps": len(workflow.steps)}
            )
        
        return CommandResult(
            success=False,
            response="Could not save workflow. Make sure you added at least one step."
        )
    
    def handle_run_workflow(self, params: str, full_text: str) -> CommandResult:
        """Handle 'run workflow [name]' command."""
        # Extract workflow name
        name = params.strip() if params else ""
        
        # Also check for "run [workflow_name]" pattern
        if not name:
            match = re.search(r"run\s+(.+)", full_text.lower())
            if match:
                name = match.group(1).strip()
        
        if not name:
            workflows = ", ".join(self.workflows.keys())
            return CommandResult(
                success=False,
                response=f"Which workflow? Available: {workflows}"
            )
        
        success, message = self.run_workflow(name)
        return CommandResult(success=success, response=message)
    
    def handle_list_workflows(self, params: str, full_text: str) -> CommandResult:
        """Handle 'list workflows' command."""
        if not self.workflows:
            return CommandResult(
                success=True,
                response="No workflows available. Say 'create workflow [name]' to make one."
            )
        
        presets = [n for n, w in self.workflows.items() if w.is_preset]
        custom = [n for n, w in self.workflows.items() if not w.is_preset]
        
        response = f"I have {len(self.workflows)} workflows. "
        if presets:
            response += f"Built-in: {', '.join(presets)}. "
        if custom:
            response += f"Custom: {', '.join(custom)}. "
        response += "Say 'run [name]' to execute."
        
        return CommandResult(
            success=True,
            response=response,
            data={"presets": presets, "custom": custom}
        )
    
    def handle_delete_workflow(self, params: str, full_text: str) -> CommandResult:
        """Handle 'delete workflow [name]' command."""
        name = params.strip() if params else ""
        
        if not name:
            return CommandResult(
                success=False,
                response="Which workflow should I delete?"
            )
        
        # Check if preset
        for wf_name, wf in self.workflows.items():
            if wf_name.lower() == name.lower() and wf.is_preset:
                return CommandResult(
                    success=False,
                    response=f"Cannot delete built-in workflow '{wf_name}'."
                )
        
        if self.delete_workflow(name):
            return CommandResult(
                success=True,
                response=f"Workflow '{name}' deleted."
            )
        
        return CommandResult(
            success=False,
            response=f"Workflow '{name}' not found."
        )


# Quick test
if __name__ == "__main__":
    service = WorkflowService()
    
    print("=== Workflow Service Test ===")
    print(f"Workflows: {service.list_workflows()}")
    
    # Test running a preset
    print("\n1. Running 'system check' workflow...")
    success, msg = service.run_workflow("system check")
    print(f"   Result: {msg}")
    
    print("\nSUCCESS!")
