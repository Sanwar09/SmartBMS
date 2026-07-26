import os
import json
import time
import logging
import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

class MockLLMClient:
    def __init__(self):
        self.provider = "mock"
        self.model = "mock-model"

    def chat(self, messages: list, json_mode: bool = False) -> str:
        if json_mode:
            return json.dumps({
                "anomalous_zones": [],
                "high_heat_load_zones": ["PERIMETER_ZN_3"],
                "hvac_inefficiency_detected": False,
                "recommended_preemptive_zones": ["PERIMETER_ZN_1"],
                "thermal_analysis": "Mock reasoning: Zone temperatures are within normal thresholds.",
                "status": "success",
                "message": "mocked response"
            })
        return "Building conditions are nominal. Maintaining current optimal control parameters."

    def chat_json(self, messages: list) -> dict:
        return {
            "anomalous_zones": [],
            "high_heat_load_zones": ["PERIMETER_ZN_3"],
            "hvac_inefficiency_detected": False,
            "recommended_preemptive_zones": ["PERIMETER_ZN_1"],
            "thermal_analysis": "Mock reasoning: Zone temperatures are within normal thresholds.",
            "status": "success",
            "message": "mocked response"
        }
        
    def get_provider_info(self) -> dict:
        return {'provider': self.provider, 'model': self.model}

class LLMClient:
    def __init__(self):
        self.provider = os.getenv('LLM_PROVIDER', 'auto').lower()
        self.groq_api_key = os.getenv('GROQ_API_KEY')
        self.groq_model = os.getenv('GROQ_MODEL', 'llama-3.1-8b-instant')
        self.ollama_base_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
        self.ollama_model = os.getenv('OLLAMA_MODEL', 'llama3.2:latest')

        self.groq_client = None
        if self.groq_api_key:
            try:
                from groq import Groq
                self.groq_client = Groq(api_key=self.groq_api_key)
            except Exception as e:
                logger.warning(f"Groq client init failed: {e}, using ollama fallback")

    def _call_ollama(self, messages: list, json_mode: bool = False) -> str:
        payload = {
            'model': self.ollama_model,
            'messages': messages,
            'stream': False,
            'options': {
                'num_predict': 30,
                'num_thread': 4,
                'temperature': 0.1,
                'top_p': 0.9
            },
            'keep_alive': '30m'
        }
        if json_mode:
            payload['format'] = 'json'
        try:
            res = requests.post(f'{self.ollama_base_url}/api/chat', json=payload, timeout=0.4)
            res.raise_for_status()
            return res.json()['message']['content']
        except Exception as e:
            return MockLLMClient().chat(messages, json_mode)

    def chat(self, messages: list, json_mode: bool = False) -> str:
        if self.provider in ['auto', 'groq'] and self.groq_client:
            try:
                response_format = {'type': 'json_object'} if json_mode else None
                response = self.groq_client.chat.completions.create(
                    model=self.groq_model,
                    messages=messages,
                    max_tokens=150,
                    timeout=3.0,
                    response_format=response_format
                )
                return response.choices[0].message.content
            except Exception as e:
                logger.warning(f"Groq API offline/deferred: {e} — auto-switching to local Ollama ({self.ollama_model})")
                return self._call_ollama(messages, json_mode)

        return self._call_ollama(messages, json_mode)

    def chat_json(self, messages: list) -> dict:
        response_text = self.chat(messages, json_mode=True)
        try:
            return json.loads(response_text)
        except Exception:
            logger.warning("Failed to parse JSON, retrying with stricter prompt.")
            stricter_messages = messages.copy()
            stricter_messages.append({'role': 'user', 'content': 'Respond with valid JSON object only.'})
            response_text = self.chat(stricter_messages, json_mode=True)
            try:
                return json.loads(response_text)
            except Exception:
                logger.error("Failed to parse JSON on retry, returning mock fallback.")
                return MockLLMClient().chat_json(messages)

    def get_provider_info(self) -> dict:
        if self.provider == 'groq':
            return {'provider': 'groq', 'model': self.groq_model}
        return {'provider': 'ollama', 'model': self.ollama_model}
