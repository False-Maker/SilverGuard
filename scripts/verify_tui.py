import time
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from silver_agent.ui.console import SilverConsole

def main():
    print("Initializing Linear Geek Console (Panel Edition)...")
    # Simulate Filter Level: INFO
    console = SilverConsole(use_live_display=True, log_filter_level="INFO")
    
    try:
        console.set_connected(True)
        console.log("System initialized", "success")
        time.sleep(0.5)
        
        # 1. Simulate User Speech (Green Panel)
        console.update_state("LISTENING")
        console.print_user_input("帮我查一下去北京的机票")
        console.update_state("PROCESSING")
        time.sleep(0.5)
        
        # 2. Simulate AI Thinking (Dim Green Text)
        console.print_thought("Detected intent: Flight Booking")
        time.sleep(0.3)
        console.print_thought("Destination: Beijing")
        time.sleep(0.3)
        console.print_thought("Checking installed apps...")
        
        # 3. Simulate Action (Magenta Panel)
        console.print_action("Launch App", "App: Ctrip (携程旅行)")
        console.log("App launched successfully", "success")
        time.sleep(0.5)
        
        # 4. Simulate AI Response (Cyan Panel)
        console.update_state("AI_SPEAKING")
        console.print_ai_response("好的，已经为您打开携程。您想出发去哪里？")
        
        time.sleep(1)
        console.update_state("IDLE")
        
    except KeyboardInterrupt:
        pass
    except Exception as e:
        console.log(f"Error: {e}", "error")

if __name__ == "__main__":
    main()
