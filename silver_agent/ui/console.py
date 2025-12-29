"""Rich console UI for SilverGuard - Linear Geek Mode."""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.markdown import Markdown
from datetime import datetime
import logging

class SilverConsole:
    """
    Linear scrolling console for SilverGuard.
    Uses Rich to provide styled output without "taking over" the screen (no Live/Layout).
    """

    def __init__(self, use_live_display: bool = True, log_filter_level: str = "INFO"):
        self.console = Console()
        self.use_live_display = use_live_display # Maintained for compatibility, but strictly linear now
        self.log_filter_level = logging.getLevelName(log_filter_level.upper())
        if not isinstance(self.log_filter_level, int):
             self.log_filter_level = logging.INFO


    def log(self, message: str, level: str = "info"):
        """Print a styled log line."""
        lvl = logging.getLevelName(level.upper())
        if not isinstance(lvl, int):
            lvl = logging.INFO
            
        if lvl < self.log_filter_level:
            return

        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # Linear Style (No Panels for logs, just clean text)
        if level.lower() == "error":
            self.console.print(f"[dim]{timestamp}[/dim] [red]❌ {message}[/red]")
        elif level.lower() == "warning":
            self.console.print(f"[dim]{timestamp}[/dim] [yellow]⚠️  {message}[/yellow]")
        elif level.lower() == "success":
            self.console.print(f"[dim]{timestamp}[/dim] [green]✅ {message}[/green]")
        elif level.lower() == "debug":
            self.console.print(f"[dim]{timestamp} • {message}[/dim]")
        else: # INFO
            # Beautify common system messages
            style = "white"
            icon = "•"
            if "Started" in message or "Connecting" in message:
                 icon = "🚀"
                 style = "bold cyan"
            elif "State changed" in message:
                 icon = "🔄"
                 style = "cyan"
            
            self.console.print(f"[dim]{timestamp}[/dim] [blue]{icon}[/blue] [{style}]{message}[/{style}]")

    def print_user_input(self, text: str):
        """Display user speech in a Green Panel (Classic Geek Mode)."""
        panel = Panel(
            Text(text, style="bold white"),
            title="[bold green]👤 User Speaking[/bold green]",
            border_style="green",
            padding=(0, 1),
            expand=False
        )
        self.console.print(panel)

    def print_thought(self, text: str):
        """Display AI thought process (Subtle)."""
        # Match the "chain of thought" green/dim aesthetic
        self.console.print(f"[dim green]💭 {text}[/dim green]")

    def print_action(self, action_type: str, details: str):
        """Display a phone operation in Magenta Panel."""
        panel = Panel(
            Text(details, style="white"),
            title=f"[bold magenta]📱 Action: {action_type}[/bold magenta]",
            border_style="magenta",
            padding=(0, 1),
            expand=False
        )
        self.console.print(panel)

    def print_ai_response(self, text: str):
        """Display AI's final response in Cyan Panel."""
        panel = Panel(
            Text(text, style="bold cyan"),
            title="[bold cyan]🤖 AI Response[/bold cyan]",
            border_style="cyan",
            padding=(0, 1),
            expand=False
        )
        self.console.print(panel)

    def update_state(self, state: str):
        """Log state change."""
        self.log(f"State changed to: [bold]{state}[/bold]", "info")

    def update_vad_status(self, status: str):
        """Log VAD status change (optional, maybe too noisy)."""
        # Only log significant changes or keep it minimal
        # self.log(f"VAD: {status}", "debug")
        pass
        
    def update_thought(self, text: str, append: bool = False):
        """Compatibility shim for old API - just print it."""
        # Clean up newlines if it's just a small chunk
        clean_text = text.strip()
        if clean_text:
            self.console.print(f"[dim]⚡ {clean_text}[/dim]")

    def update_metrics(self, prompt_tokens=0, completion_tokens=0, cost=0.0):
        """Log metrics."""
        self.log(f"Usage: {prompt_tokens}+{completion_tokens} tokens (~¥{cost:.4f})", "info")

    def set_connected(self, connected: bool):
        status = "Connected" if connected else "Disconnected"
        self.log(f"Connection Status: {status}", "success" if connected else "warning")

    def close(self):
        pass
