"""Action Router for Hybrid Fast Path - Direct action matching from transcripts."""

import re
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class ActionRouter:
    """
    Router for matching simple user commands to direct actions.
    
    Supports fast path execution for common commands like:
    - "打开[App]" -> Launch(app)
    - "返回" -> Back()
    - "桌面"/"主页" -> Home()
    """
    
    def __init__(self):
        """Initialize the action router with pattern matchers."""
        # Pattern: "打开" + app name (in Chinese)
        # Matches: "打开微信", "打开设置", "打开淘宝" etc.
        self.launch_pattern = re.compile(
            r'^(打开|启动|帮我打开)\s*([^\s]+)$',
            re.IGNORECASE
        )
        
        # Pattern: "返回" or "返回键"
        self.back_pattern = re.compile(r'^(返回|返回键|后退)$', re.IGNORECASE)
        
        # Pattern: "桌面" or "主页" or "主屏幕"
        self.home_pattern = re.compile(r'^(桌面|主页|主屏幕|回到桌面|回到主页|退回桌面)$', re.IGNORECASE)
        
        # Pattern: "停止" or "结束"
        self.stop_pattern = re.compile(r'^(停止|停止任务|结束|结束任务|完成了|终止)$', re.IGNORECASE)

        # Swipe Patterns
        # Up: "上滑", "向上滑", "下翻" (Drag from bottom to top)
        self.swipe_up_pattern = re.compile(r'^(上滑|向上滑|下翻|向上滑动)$', re.IGNORECASE)
        
        # Down: "下滑", "向下滑", "上翻" (Drag from top to bottom)
        self.swipe_down_pattern = re.compile(r'^(下滑|向下滑|上翻|向下滑动)$', re.IGNORECASE)
        
        # Left: "左滑", "向左滑" (Drag from right to left)
        self.swipe_left_pattern = re.compile(r'^(左滑|向左滑|向左滑动)$', re.IGNORECASE)
        
        # Right: "右滑", "向右滑" (Drag from left to right)
        self.swipe_right_pattern = re.compile(r'^(右滑|向右滑|向右滑动)$', re.IGNORECASE)
    
    def match(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Match text to a direct action.
        
        Args:
            text: User input text to match.
            
        Returns:
            Action dictionary if matched, None otherwise.
            Format: {"action": "Launch|Back|Home", "app": "app_name"} (for Launch)
        """
        if not text or not text.strip():
            return None
        
        text = text.strip()
        
        # Try Launch pattern: "打开[App]"
        match = self.launch_pattern.match(text)
        if match:
            app_name = match.group(2)
            # 🔧 Strip trailing punctuation (Chinese and English)
            app_name = app_name.rstrip('，。！？、,!?.')
            if not app_name:  # If nothing left after stripping, skip
                return None
            logger.info(f"⚡ Fast Path: Matched Launch pattern - app: '{app_name}'")
            return {
                "action": "Launch",
                "app": app_name,
                "_metadata": "fast_path"
            }
        
        # Try Back pattern
        if self.back_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Back pattern")
            return {
                "action": "Back",
                "_metadata": "fast_path"
            }
        
        # Try Home pattern
        if self.home_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Home pattern")
            return {
                "action": "Home",
                "_metadata": "fast_path"
            }

        # Try Stop pattern
        if self.stop_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Stop pattern")
            return {
                "action": "finish",
                "message": "用户请求停止任务",
                "_metadata": "finish"
            }

        # Try Swipe patterns
        if self.swipe_up_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Swipe Up pattern")
            return {
                "action": "Swipe",
                "start": [500, 800],
                "end": [500, 200],
                "_metadata": "fast_path"
            }
        
        if self.swipe_down_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Swipe Down pattern")
            return {
                "action": "Swipe",
                "start": [500, 200],
                "end": [500, 800],
                "_metadata": "fast_path"
            }
        
        if self.swipe_left_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Swipe Left pattern")
            return {
                "action": "Swipe",
                "start": [800, 500],
                "end": [200, 500],
                "_metadata": "fast_path"
            }
            
        if self.swipe_right_pattern.match(text):
            logger.info("⚡ Fast Path: Matched Swipe Right pattern")
            return {
                "action": "Swipe",
                "start": [200, 500],
                "end": [800, 500],
                "_metadata": "fast_path"
            }
        
        return None

