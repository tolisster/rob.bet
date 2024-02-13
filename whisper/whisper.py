import logging
from io import BytesIO

from speech_recognition.audio import AudioData
from whisper.languages import TO_LANGUAGE_CODE


def recognize_whisper_api(
    audio_data: "AudioData",
    *,
    model: str = "whisper-1",
    openai,
    language
):
    """
    Performs speech recognition on ``audio_data`` (an ``AudioData`` instance), using the OpenAI Whisper API.

    This function requires an OpenAI account; visit https://platform.openai.com/signup, then generate API Key in `User settings <https://platform.openai.com/account/api-keys>`__.

    Detail: https://platform.openai.com/docs/guides/speech-to-text

    Raises a ``speech_recognition.exceptions.SetupError`` exception if there are any issues with the openai installation, or the environment variable is missing.
    """
    if not isinstance(audio_data, AudioData):
        raise ValueError("``audio_data`` must be an ``AudioData`` instance")

    wav_data = BytesIO(audio_data.get_wav_data())
    wav_data.name = "SpeechRecognition_audio.wav"

    decoding_as_failed = False
    temperature = 0.1
    while True:
        decoding_as_failed = False

        logging.info('Openai audio transcribe temperature %.1f', temperature)

        if language:
            transcript = openai.audio.transcriptions.create(model=model, file=wav_data, response_format="verbose_json", temperature=temperature, language=language)
        else:
            transcript = openai.audio.transcriptions.create(model=model, file=wav_data, response_format="verbose_json", temperature=temperature)
        logging.debug(transcript.model_dump_json())

        if transcript.language == 'nynorsk':
            logging.info('nynorsk')
            return None, None

        if not transcript.segments or transcript.segments[0]["avg_logprob"] > -1 and transcript.segments[0]["compression_ratio"] < 2.4:
            break

        logging.warning('Transcribe decoding as failed')
        decoding_as_failed = True
        if temperature > 1.0:
            logging.warning('Temperature is exceeded')
            break
        temperature += 0.2
        wav_data.seek(0)

    if transcript.segments and transcript.segments[0]["no_speech_prob"] < 0.6:
        return transcript.text, TO_LANGUAGE_CODE[transcript.language]

    logging.info('silence')
    return None, None
