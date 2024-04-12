import time
import speech_recognition as sr
from audio_track import AudioTrack
from whisper.whisper import recognize_whisper_api
import threading

class CallPickUp():
    def __init__(self, conn, openai, textQueue, speechToAudioEvent, language, data_folder_path):
        self.openai = openai
        self.textQueue = textQueue
        self.speechToAudioEvent = speechToAudioEvent
        self.conn = conn
        self.language = language
        self.data_folder_path = data_folder_path

        recognizer = sr.Recognizer()
        self.audioTrack = AudioTrack()
        #with self.audioTrack.source as source:
        #    recognizer.adjust_for_ambient_noise(source)
        self.stop_listening = recognizer.listen_in_background(self.audioTrack.source, self.listen_callback, phrase_time_limit=7)

        self.audioTrack.putSubscription(self.conn.audio.subscribe())

    def recognize(self, start_time, audio):
        try:
            with open("microphone-results.wav", "wb") as f:
                f.write(audio.get_wav_data())

            recognized_text, recognized_lang = recognize_whisper_api(audio_data=audio, openai=self.openai, language=self.language)
            print(time.ctime(start_time), recognized_lang, recognized_text)
            if recognized_text and recognized_lang:
                self.conn.put_nowait({ "command": "lang", "lang": recognized_lang })
                self.textQueue.put_nowait((start_time, recognized_text, recognized_lang))

        except sr.UnknownValueError:
            print("Speech Recognition could not understand audio")
        except sr.RequestError as e:
            print("Could not request results from Speech Recognition service; {0}".format(e))

    def listen_callback(self, recognizer, audio):
        duration = len(audio.frame_data) / audio.sample_rate / audio.sample_width
        start_time = time.time() - duration
        if duration > 0.1 and not self.speechToAudioEvent.is_set():
            threading.Thread(target=self.recognize, args=(start_time, audio), name="recognizer").start()

        try:
            timestr = time.strftime("%Y%m%d-%H%M%S", time.localtime(start_time))
            audio_file_path = f"{self.data_folder_path}/microphone-{timestr}"
        except NameError:
            audio_file_path = "microphone"

        with open(f"{audio_file_path}.wav", "wb") as f:
            f.write(audio.get_wav_data())

    def close(self):
        self.audioTrack.close()
        self.stop_listening()
