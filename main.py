
import sys
import os
import time
import winsound
from src.wake_trigger import WakeWordDetector
from src.xf_asr import ASRClient
from src.xf_tts import TTSClient
from src.llm_agent import LLMAgent

def play_wake_sound():
    # High pitch, short beep
    winsound.Beep(1000, 200)

def play_asr_start_sound():
    # Rising tone
    winsound.Beep(600, 100)

def play_asr_end_sound():
    # Falling tone
    winsound.Beep(400, 100)

def main():
    print("Initializing Smart Chat...")
    
    # Initialize components
    detector = WakeWordDetector()
    asr = ASRClient()
    tts = TTSClient()
    
    print("Initializing LLM Agent (MiniMax + MCP Tools)...")
    agent = LLMAgent()
    
    print("System Ready.")
    
    # State variable to track if we came from an interruption
    woken_by_interruption = False
    
    while True:
        try:
            # 1. Wait for Wake Word (if not already woken by interruption)
            if not woken_by_interruption:
                print("\n--- Idle Mode ---")
                detector.wait_for_wake()
                # Wake detected!
                play_wake_sound()
            
            # Reset flag for this cycle
            woken_by_interruption = False
            
            print("--- Interaction Mode ---")
            
            # 2. Start ASR
            # Ensure detector is stopped (handled by wait_for_wake finally block)
            print("Listening for command...")
            play_asr_start_sound()
            asr.start()
            play_asr_end_sound()
            
            user_text = asr.final_result
            print(f"> User said: {user_text}")
            
            if not user_text:
                print("No speech detected or recognition failed.")
                continue
                
            # 3. Process Command (LLM Agent)
            print("Thinking...")
            ai_response = agent.chat_sync(user_text)
            print(f"> AI Response: {ai_response}")
            
            # 4. output TTS with Interruption Enable
            
            # Mutable object to capture interruption state in callback
            state = {"interrupted": False}

            # Define interrupt callback
            def interrupt_callback():
                print("!!! Interruption Detected !!!")
                state["interrupted"] = True
                tts.stop()
            
            # Start detector in background to listen for wake word during playback
            detector.start_listening_background(callback=interrupt_callback)
            
            # Speak (blocking)
            tts.speak(ai_response)
            
            # Stop detector (if it's still running)
            detector.stop()
            
            if state["interrupted"]:
                print("Conversation interrupted by wake word. restarting listening...")
                woken_by_interruption = True
                play_wake_sound() # Acknowledge the interruption wake word
                continue # Skip the rest, go back to start of loop which will skip wait_for_wake

            if "再见" in user_text:
                break
                
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"Error in main loop: {e}")
            # Ensure resources are cleaned up if needed
            detector.stop()
            time.sleep(1)

if __name__ == "__main__":
    main()



