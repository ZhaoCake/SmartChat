import websocket
import datetime
import hashlib
import base64
import hmac
import json
from urllib.parse import urlencode
import time
import ssl
from wsgiref.handlers import format_date_time
from datetime import datetime
from time import mktime
import threading
import pyaudio
import queue
from .config import XF_APP_ID, XF_API_KEY, XF_API_SECRET
from .xf_auth import XFAuth

class TTSClient:
    def __init__(self):
        self.app_id = XF_APP_ID
        self.api_key = XF_API_KEY
        self.api_secret = XF_API_SECRET
        self.auth = XFAuth(self.app_id, self.api_key, self.api_secret)
        self.url = "wss://tts-api.xfyun.cn/v2/tts"
        
        self.ws = None
        self.p = None
        self.stream = None
        self.audio_queue = queue.Queue()
        self.is_playing = False
        self.playback_thread = None

    def on_message(self, ws, message):
        try:
            message = json.loads(message)
            code = message["code"]
            sid = message["sid"]
            audio = message["data"]["audio"]
            audio = base64.b64decode(audio)
            status = message["data"]["status"]
            
            if code != 0:
                errMsg = message["message"]
                print(f"TTS Error: {errMsg} code: {code}")
            else:
                self.audio_queue.put(audio)
                if status == 2:
                    print("TTS Audio received completely.")
                    self.ws.close()
        except Exception as e:
            print("TTS Message processing error:", e)

    def on_error(self, ws, error):
        print("TTS Error:", error)

    def on_close(self, ws, close_status_code, close_msg):
        print("TTS Connection Closed")

    def on_open(self, ws):
        print("TTS Connection Opened")
        d = {
            "common": {"app_id": self.app_id},
            "business": {
                "aue": "raw",
                "vcn": "xiaoyan",
                "speed": 50,
                "volume": 50,
                "pitch": 50,
                "bgs": 0,
                "tte": "UTF8"
            },
            "data": {
                "status": 2,
                "text": str(base64.b64encode(self.text.encode('utf-8')), "utf-8")
            }
        }
        ws.send(json.dumps(d))

    def _play_audio_worker(self):
        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(format=pyaudio.paInt16,
                                  channels=1,
                                  rate=16000,
                                  output=True)
        self.is_playing = True
        
        try:
            while self.is_playing or not self.audio_queue.empty():
                try:
                    # Non-blocking get with timeout to check for is_playing flag
                    data = self.audio_queue.get(timeout=0.1)
                    if data:
                        self.stream.write(data)
                except queue.Empty:
                    # If queue is empty:
                    # If ws is closed (we implicitly know if we got status 2) and queue empty, we are done.
                    # But here checking 'is_playing' which is controlled by stop() or end of stream logic.
                    # Wait, how do we know when to finish naturally?
                    # The WS closes when status=2. But we might still have data in queue.
                    # We continue loop while queue is not empty.
                    # If queue is empty, and WS is closed... we need a flag 'receiving_finished'
                    if not self.ws or not self.ws.keep_running: 
                         # ws connection finished, and queue empty -> done
                         break
                    continue
                except Exception as e:
                    print(f"Playback error: {e}")
                    break
        finally:
            self.is_playing = False
            if self.stream:
                self.stream.stop_stream()
                self.stream.close()
            if self.p:
                self.p.terminate()

    def speak(self, text):
        self.text = text
        self.audio_queue = queue.Queue() # Reset queue
        
        # Start playback thread
        self.playback_thread = threading.Thread(target=self._play_audio_worker)
        self.playback_thread.start()
        
        # Start websocket
        request_url = self.auth.create_url(self.url)
        self.ws = websocket.WebSocketApp(request_url,
                                         on_message=self.on_message,
                                         on_error=self.on_error,
                                         on_close=self.on_close)
        self.ws.on_open = self.on_open
        self.ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})
        
        # Wait for playback to finish naturally
        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join()

    def stop(self):
        """Interrupt playback"""
        self.is_playing = False
        # Clear queue to stop immediate playback
        with self.audio_queue.mutex:
            self.audio_queue.queue.clear()
        
        if self.ws:
            self.ws.close()
