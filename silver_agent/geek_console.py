import logging
import time
from collections import deque
from typing import Optional

from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.logging import RichHandler
from rich.text import Text
from rich.table import Table
from rich import box

class GeekConsole:
    """
    A Rich TUI Dashboard for the SilverAgent 'Geek Mode'.
    Displays real-time status, logs, and thought process in a split-pane layout.
    """
    def __init__(self):
        self.console = Console()
        self.layout = Layout()
        self.status = "IDLE"
        self.log_buffer = deque(maxlen=50)  # Keep last 50 log lines
        self.thought_buffer = deque(maxlen=20) # Keep last 20 thought lines
        self.live: Optional[Live] = None
        self.start_time = time.time()
        
        # Token usage tracking (Geek Mode Debug)
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        
        # Setup layout
        self.layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main", ratio=1),
            Layout(name="footer", size=3)
        )
        self.layout["main"].split_row(
            Layout(name="left", ratio=1),
            Layout(name="right", ratio=1)
        )
        
        # Initial refresh
        self._refresh_layout()

    def start(self):
        """Start the Live display."""
        if self.live:
            return
            
        self.live = Live(
            self.layout, 
            refresh_per_second=4, 
            screen=True, 
            auto_refresh=False
        )
        self.live.start() # Manually start
        # We will manually call update() often or rely on periodic updates

    def stop(self):
        """Stop the Live display."""
        if self.live:
            self.live.stop()
            self.live = None

    def update_status(self, status: str):
        """Update the agent status (IDLE, LISTENING, THINKING, ACTING)."""
        self.status = status
        self._refresh_layout()
        if self.live:
            self.live.refresh()

    def log(self, message: str, level: str = "INFO"):
        """Add a log message to the buffer."""
        timestamp = time.strftime("%H:%M:%S")
        icon = "📝"
        if "mic" in message.lower() or "list" in message.lower(): icon = "🎤"
        if "speech" in message.lower() or "speak" in message.lower(): icon = "🗣️"
        if "think" in message.lower(): icon = "💭"
        if "action" in message.lower(): icon = "⚡"
        if "error" in message.lower() or level == "ERROR": icon = "❌"
        
        formatted_msg = f"[{timestamp}] {icon} {message}"
        self.log_buffer.append(formatted_msg)
        self._refresh_layout()
        if self.live:
            self.live.refresh()

    def update_thought(self, thought_text: str):
        """Update the thought process display."""
        # Split multiline thoughts and add to buffer
        for line in thought_text.split('\n'):
            if line.strip():
                self.thought_buffer.append(line)
        self._refresh_layout()
        if self.live:
            self.live.refresh()
    
    def update_token_usage(self, prompt_tokens: int, completion_tokens: int):
        """Update token usage statistics (Geek Mode Debug)."""
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self._refresh_layout()
        if self.live:
            self.live.refresh()
            
    def _get_header(self) -> Panel:
        elapsed = time.time() - self.start_time
        status_color = "green"
        if self.status == "LISTENING": status_color = "red"
        if self.status == "THINKING": status_color = "yellow"
        if self.status == "ACTING": status_color = "blue"
        
        grid = Table.grid(expand=True)
        grid.add_column(justify="left", ratio=1)
        grid.add_column(justify="right")
        grid.add_row(
            f"[bold {status_color}]● {self.status}[/]",
            f"SilverAgent v1.0 | Uptime: {int(elapsed)}s"
        )
        return Panel(grid, style=f"bold {status_color}", box=box.ROUNDED)

    def _get_logs_panel(self) -> Panel:
        log_text = "\n".join(list(self.log_buffer))
        return Panel(
            log_text, 
            title="📜 System Logs", 
            border_style="cyan",
            box=box.ROUNDED
        )
        
    def _get_thought_panel(self) -> Panel:
        thought_text = "\n".join(list(self.thought_buffer))
        return Panel(
            thought_text, 
            title="🧠 Thought Process", 
            border_style="magenta",
            box=box.ROUNDED
        )
    
    def _get_footer(self) -> Panel:
        total_tokens = self.total_prompt_tokens + self.total_completion_tokens
        # Estimated cost (GLM-4-Flash rates: ￥0.001/1k prompt tokens, ￥0.001/1k completion tokens)
        estimated_cost = (self.total_prompt_tokens * 0.001 / 1000) + (self.total_completion_tokens * 0.001 / 1000)
        
        footer_text = f"Press [bold red]Ctrl+C[/] to exit | Tokens: [cyan]{total_tokens}[/] (Prompt: {self.total_prompt_tokens}, Completion: {self.total_completion_tokens}) | Cost: ¥{estimated_cost:.4f} | [bold yellow]GEEK MODE ENABLED[/]"
        return Panel(
            footer_text, 
            style="dim", 
            box=box.ROUNDED
        )

    def _refresh_layout(self):
        self.layout["header"].update(self._get_header())
        self.layout["left"].update(self._get_logs_panel())
        self.layout["right"].update(self._get_thought_panel())
        self.layout["footer"].update(self._get_footer())
        if self.live:
            self.live.refresh()
