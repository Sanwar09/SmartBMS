import os

class SpeechToText:
    def __init__(self, model_size: str = 'base'):
        self.model_size = model_size
        self.model = None
        self.DEMO_FALLBACK = [
            'Cool down the conference room, we have a meeting',
            'The server room is overheating, increase cooling',
            'Reduce energy usage, we are in peak hours',
            'What is the current comfort level in zone 3',
            'Show me the fault history'
        ]
        self._fallback_index = 0
        
    def _load_model(self):
        if self.model is None:
            try:
                import whisper
                self.model = whisper.load_model(self.model_size)
            except ImportError:
                self.model = "UNAVAILABLE"
                
    def transcribe_from_mic(self, duration_seconds: int = 5) -> dict:
        try:
            import sounddevice as sd
            import soundfile as sf
            
            fs = 16000
            recording = sd.rec(int(duration_seconds * fs), samplerate=fs, channels=1)
            sd.wait()
            
            os.makedirs(r"c:\Honeywell\tmp", exist_ok=True)
            path = r"c:\Honeywell\tmp\recording.wav"
            sf.write(path, recording, fs)
            
            return self.transcribe_file(path)
        except Exception as e:
            text = self.DEMO_FALLBACK[self._fallback_index % len(self.DEMO_FALLBACK)]
            self._fallback_index += 1
            return {
                'text': text,
                'confidence': 0.9,
                'duration_recorded': duration_seconds,
                'success': False,
                'error': str(e)
            }
            
    def transcribe_file(self, audio_path: str) -> dict:
        self._load_model()
        if self.model == "UNAVAILABLE":
            return {
                'text': '',
                'success': False,
                'error': 'whisper library not installed'
            }
            
        try:
            result = self.model.transcribe(audio_path)
            return {
                'text': result['text'],
                'confidence': 1.0,
                'duration_recorded': 0,
                'success': True,
                'error': None
            }
        except Exception as e:
            return {
                'text': '',
                'success': False,
                'error': str(e)
            }
            
    def is_available(self) -> bool:
        try:
            import whisper
            import sounddevice
            import soundfile
            return True
        except ImportError:
            return False
            
    def get_model_info(self) -> dict:
        return {
            'model_size': self.model_size,
            'device': 'cpu',
            'loaded': self.model is not None and self.model != "UNAVAILABLE"
        }
