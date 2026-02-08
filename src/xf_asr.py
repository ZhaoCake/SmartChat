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
from .config import XF_APP_ID, XF_API_KEY, XF_API_SECRET
from .xf_auth import XFAuth

STATUS_FIRST_FRAME = 0
STATUS_CONTINUE_FRAME = 1
STATUS_LAST_FRAME = 2

class ASRClient:
    def __init__(self, callback=None):
        self.app_id = XF_APP_ID
        self.api_key = XF_API_KEY
        self.api_secret = XF_API_SECRET
        self.auth = XFAuth(self.app_id, self.api_key, self.api_secret)
        self.url = "wss://iat-api.xfyun.cn/v2/iat"
        
        # Callback for final result
        self.callback = callback
        
        self.ws = None
        self.audio_stream = None
        self.p = None
        self.is_recording = False
        self.final_result = ""

    def on_message(self, ws, message):
        try:
            code = json.loads(message)["code"]
            sid = json.loads(message)["sid"]
            if code != 0:
                errMsg = json.loads(message)["message"]
                print(f"ASR Error: {errMsg} code: {code}")
            else:
                data = json.loads(message)["data"]["result"]["ws"]
                result = ""
                for i in data:
                    for w in i["cw"]:
                        result += w["w"]
                
                # print(f"Partial Result: {result}")
                self.final_result += result
                
                # Check status to see if it is the last frame
                status = json.loads(message)["data"]["status"]
                if status == 2:
                    print("ASR Session Finished.")
                    self.close()
                    if self.callback:
                        self.callback(self.final_result)
        except Exception as e:
            print("ASR Message processing error:", e)

    def on_error(self, ws, error):
        print("ASR Error:", error)

    def on_close(self, ws, close_status_code, close_msg):
        print("ASR Connection Closed")

    def on_open(self, ws):
        print("ASR Connection Opened")
        
        def run(*args):
            status = STATUS_FIRST_FRAME
            interval = 0.04  # 40ms
            frame_size = 1280  # 16k sample rate, 1 channel, 16bit = 32000 bytes/s. 40ms = 1280 bytes
            
            self.p = pyaudio.PyAudio()
            self.audio_stream = self.p.open(format=pyaudio.paInt16,
                                            channels=1,
                                            rate=16000,
                                            input=True,
                                            frames_per_buffer=frame_size)
            
            print("ASR Recording started...")
            self.is_recording = True
            
            try:
                while self.is_recording:
                    buf = self.audio_stream.read(frame_size)
                    if not buf:
                        status = STATUS_LAST_FRAME
                    
                    if status == STATUS_FIRST_FRAME:
                        d = {
                            "common": {"app_id": self.app_id},
                            "business": {
                                "domain": "iat",
                                "language": "zh_cn",
                                "accent": "mandarin",
                                "vinfo":1,
                                "vad_eos": 2000 # Wait 2s for silence to end
                            },
                            "data": {
                                "status": 0,
                                "format": "audio/L16;rate=16000",
                                "encoding": "raw",
                                "audio": str(base64.b64encode(buf), 'utf-8')
                            }
                        }
                        ws.send(json.dumps(d))
                        status = STATUS_CONTINUE_FRAME
                    elif status == STATUS_CONTINUE_FRAME:
                        d = {
                            "data": {
                                "status": 1,
                                "format": "audio/L16;rate=16000",
                                "encoding": "raw",
                                "audio": str(base64.b64encode(buf), 'utf-8')
                            }
                        }
                        ws.send(json.dumps(d))
                    elif status == STATUS_LAST_FRAME:
                        d = {
                            "data": {
                                "status": 2,
                                "format": "audio/L16;rate=16000",
                                "encoding": "raw",
                                "audio": str(base64.b64encode(buf), 'utf-8')
                            }
                        }
                        ws.send(json.dumps(d))
                        time.sleep(1)
                        break
                    
                    # Check if audio stream is still active, maybe external stop?
                    if not self.ws or not self.ws.keep_running:
                        break
            except Exception as e:
                print("ASR Recording Error:", e)
            finally:
                if self.audio_stream:
                    self.audio_stream.stop_stream()
                    self.audio_stream.close()
                if self.p:
                    self.p.terminate()

        threading.Thread(target=run).start()

    def start(self):
        self.final_result = ""
        request_url = self.auth.create_url(self.url)
        self.ws = websocket.WebSocketApp(request_url,
                                         on_message=self.on_message,
                                         on_error=self.on_error,
                                         on_close=self.on_close)
        self.ws.on_open = self.on_open
        self.ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})

    def close(self):
        self.is_recording = False
        if self.ws:
            self.ws.close()
