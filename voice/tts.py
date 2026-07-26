import threading
import logging

_tts_lock = threading.Lock()

class TextToSpeech:
    def __init__(self, rate: int = 165, volume: float = 0.9):
        self.rate = rate
        self.volume = volume
        
    def speak(self, text: str) -> bool:
        if len(text) > 500:
            text = text[:497] + '...'
            
        logging.info(f"[TTS] Speaking: {text}")
        
        with _tts_lock:
            try:
                import pyttsx3
                self._current_engine = pyttsx3.init()
                self._current_engine.setProperty('rate', self.rate)
                self._current_engine.setProperty('volume', self.volume)
                self._current_engine.say(text)
                self._current_engine.runAndWait()
                self._current_engine = None
                return True
            except (ImportError, RuntimeError, Exception) as e:
                self._current_engine = None
                logging.debug(f"[TTS fallback] Could not speak via pyttsx3: {e}")
                print(f"[TTS] {text}")
                return False

    def stop(self):
        """Stop any currently playing speech audio."""
        try:
            if hasattr(self, '_current_engine') and self._current_engine:
                self._current_engine.stop()
                self._current_engine = None
        except Exception as e:
            logging.debug(f"[TTS stop error]: {e}")
            
    def speak_async(self, text: str):
        t = threading.Thread(target=self.speak, args=(text,), daemon=True)
        t.start()
        
    def is_available(self) -> bool:
        try:
            import pyttsx3
            return True
        except ImportError:
            return False
            
    def set_rate(self, rate: int):
        self.rate = rate
