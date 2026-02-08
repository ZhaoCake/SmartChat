import pvporcupine
import pyaudio
import struct
import sys
from .config import PORCUPINE_ACCESS_KEY

import threading
import os

class WakeWordDetector:
    def __init__(self, access_key=PORCUPINE_ACCESS_KEY):
        self.access_key = access_key
        self.porcupine = None
        self.pa = None
        self.audio_stream = None
        self.is_listening = False
        self.listener_thread = None

    def init_porcupine(self):

        try:
            # Custom model path resolution
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(current_dir)
            keyword_path = os.path.join(project_root, "resources", "早中晚_zh_windows_v4_0_0.ppn")
            model_path = os.path.join(project_root, "resources", "porcupine_params_zh.pv")

            if os.path.exists(keyword_path) and os.path.exists(model_path):
                print(f"Loading custom wake word model: {os.path.basename(keyword_path)}")
                self.porcupine = pvporcupine.create(
                    access_key=self.access_key,
                    keyword_paths=[keyword_path],
                    model_path=model_path
                )
            else:
                print(f"Custom model files not found (looking for {os.path.basename(keyword_path)} and {os.path.basename(model_path)}). Using default 'porcupine'...")
                self.porcupine = pvporcupine.create(access_key=self.access_key, keywords=['porcupine'])


        except pvporcupine.PorcupineInvalidArgumentError as e:
            print(f"One or more arguments provided to Porcupine is invalid: {e}")
            raise e
        except pvporcupine.PorcupineActivationError as e:
            print(f"AccessKey activation error. {e}")
            raise e
        except pvporcupine.PorcupineActivationLimitError as e:
            print(f"AccessKey has reached it's temporary device limit. {e}")
            raise e
        except pvporcupine.PorcupineActivationRefusedError as e:
            print(f"AccessKey refused. {e}")
            raise e
        except pvporcupine.PorcupineActivationThrottledError as e:
            print(f"AccessKey has been throttled. {e}")
            raise e
        except pvporcupine.PorcupineError as e:
            print(f"Failed to initialize Porcupine: {e}")
            raise e

    def start_listening(self, callback=None):
        """
        Starts listening for the wake word.
        :param callback: Function to call when wake word is detected.
        """
        if not self.porcupine:
            self.init_porcupine()

        self.pa = pyaudio.PyAudio()
        
        self.audio_stream = self.pa.open(
            rate=self.porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=self.porcupine.frame_length
        )


        self.is_listening = True
        print(f"Listening for wake word ...")

        try:
            while self.is_listening:
                pcm = self.audio_stream.read(self.porcupine.frame_length, exception_on_overflow=False)
                pcm = struct.unpack_from("h" * self.porcupine.frame_length, pcm)

                keyword_index = self.porcupine.process(pcm)

                if keyword_index >= 0:
                    print("\nWake word detected!")
                    if callback:
                        callback()
                    # If start_listening is used for waiting, we might need a way to break
                    
        except KeyboardInterrupt:
            print("Stopping...")
        finally:
            self._cleanup()

    def wait_for_wake(self):
        """
        Blocks until wake word detected, then stops listening and returns.
        """
        if not self.porcupine:
            self.init_porcupine()

        self.pa = pyaudio.PyAudio()
        
        self.audio_stream = self.pa.open(
            rate=self.porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=self.porcupine.frame_length
        )

        self.is_listening = True
        print(f"Waiting for wake word ...")

        try:
            while self.is_listening:
                pcm = self.audio_stream.read(self.porcupine.frame_length, exception_on_overflow=False)
                pcm = struct.unpack_from("h" * self.porcupine.frame_length, pcm)

                keyword_index = self.porcupine.process(pcm)

                if keyword_index >= 0:
                    print("\nWake word detected!")
                    return # Return to caller, cleanup in finally
                    
        except KeyboardInterrupt:
            print("Stopping...")
        finally:
            self._cleanup()


    def start_listening_background(self, callback=None):
        self.listener_thread = threading.Thread(target=self.start_listening, args=(callback,))
        self.listener_thread.daemon = True
        self.listener_thread.start()

    def stop(self):
        self.is_listening = False
        if self.listener_thread and self.listener_thread.is_alive():
            self.listener_thread.join()
    
    def _cleanup(self):
        if self.audio_stream:
            self.audio_stream.close()
            self.audio_stream = None
        if self.pa:
            self.pa.terminate()
            self.pa = None
        if self.porcupine:
            self.porcupine.delete()
            self.porcupine = None


    def run(self):
        """Simple run method for blocking execution"""
        self.start_listening()

if __name__ == "__main__":
    detector = WakeWordDetector()
    detector.run()
