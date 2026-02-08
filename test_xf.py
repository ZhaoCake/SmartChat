from src.xf_asr import ASRClient
from src.xf_tts import TTSClient
import time

def test_tts():
    print("Testing TTS...")
    client = TTSClient()
    client.speak("你好，这是一个测试。语音合成应该可以工作。")
    print("TTS Finished.")

def test_asr():
    print("Testing ASR... (Speak now)")
    client = ASRClient()
    client.start()
    print(f"ASR Result: {client.final_result}")

if __name__ == "__main__":
    # test_tts()
    test_asr()
