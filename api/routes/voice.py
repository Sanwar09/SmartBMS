"""Voice API routes — STT, TTS, and natural language building control."""

import sys
import os
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger('SmartBuilding.API.Voice')
voice_bp = Blueprint('voice', __name__)


def get_orch():
    from api.app import get_orchestrator
    return get_orchestrator()


@voice_bp.route('/voice/command', methods=['POST'])
def voice_command():
    """
    Process a voice command (text).
    POST body: {"text": "Cool down the conference room"}
    Returns: {"response": "...", "action_taken": {...}}
    """
    try:
        data = request.get_json()
        text = data.get('text', '').strip()

        if not text:
            return jsonify({'error': 'text field required'}), 400

        orch = get_orch()
        response = orch.handle_voice_command(text)

        # Speak the response
        if orch.tts.is_available():
            orch.tts.speak_async(response)

        return jsonify({
            'status': 'ok',
            'input_text': text,
            'response': response
        })
    except Exception as e:
        logger.error(f"Voice command error: {e}")
        return jsonify({'error': str(e)}), 500


@voice_bp.route('/voice/transcribe', methods=['POST'])
def transcribe_audio():
    """
    Transcribe uploaded audio file.
    Accepts multipart/form-data with 'audio' file field.
    """
    try:
        orch = get_orch()

        if 'audio' in request.files:
            audio_file = request.files['audio']
            # Save to temp file
            tmp_path = Path('c:/Honeywell/tmp/recording.wav')
            audio_file.save(str(tmp_path))
            result = orch.stt.transcribe_file(str(tmp_path))
        else:
            # No file — use mic if available, else demo fallback
            result = orch.stt.transcribe_from_mic(duration_seconds=5)

        return jsonify({'status': 'ok', 'transcription': result})
    except Exception as e:
        logger.error(f"Transcribe error: {e}")
        return jsonify({'error': str(e)}), 500


@voice_bp.route('/voice/transcribe-and-command', methods=['POST'])
def transcribe_and_command():
    """
    Full pipeline: audio → STT → LLM command → execute → TTS.
    This is the main voice control endpoint.
    """
    try:
        orch = get_orch()

        # Step 1: Get text (from audio upload or mic)
        if 'audio' in request.files:
            audio_file = request.files['audio']
            tmp_path = Path('c:/Honeywell/tmp/recording.wav')
            audio_file.save(str(tmp_path))
            stt_result = orch.stt.transcribe_file(str(tmp_path))
        elif request.is_json and request.get_json().get('text'):
            stt_result = {'text': request.get_json()['text'], 'success': True}
        else:
            stt_result = orch.stt.transcribe_from_mic(duration_seconds=5)

        if not stt_result.get('success', True) or not stt_result.get('text'):
            return jsonify({
                'status': 'stt_failed',
                'stt_result': stt_result,
                'response': 'Sorry, I could not understand the audio.'
            })

        transcribed_text = stt_result['text']
        logger.info(f"Voice command: {transcribed_text}")

        # Step 2: Process command
        response = orch.handle_voice_command(transcribed_text)

        # Step 3: Speak response (async)
        orch.tts.speak_async(response)

        return jsonify({
            'status': 'ok',
            'transcribed_text': transcribed_text,
            'response': response,
            'stt_confidence': stt_result.get('confidence', 1.0)
        })
    except Exception as e:
        logger.error(f"Voice pipeline error: {e}")
        return jsonify({'error': str(e)}), 500


@voice_bp.route('/voice/status')
def voice_status():
    """Check availability of STT and TTS components."""
    try:
        orch = get_orch()
        return jsonify({
            'status': 'ok',
            'stt_available': orch.stt.is_available(),
            'stt_model_info': orch.stt.get_model_info(),
            'tts_available': orch.tts.is_available(),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@voice_bp.route('/voice/stop', methods=['POST'])
def stop_voice():
    """Stop active TTS audio playback."""
    try:
        orch = get_orch()
        if hasattr(orch, 'tts') and orch.tts:
            orch.tts.stop()
        return jsonify({'status': 'ok', 'message': 'Voice audio stopped'})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500

