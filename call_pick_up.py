import speech_recognition as sr
from audio_track import AudioTrack
from whisper.whisper import recognize_whisper_api
import threading, queue

class CallPickUp():
    def __init__(self, conn, openai, textQueue):
        self.openai = openai
        self.textQueue = textQueue
        self.recognizeAudioQueue = queue.Queue()

        recognizer = sr.Recognizer()
        self.audioTrack = AudioTrack()
        self.running = [True]
        self.stop_listening = recognizer.listen_in_background(self.audioTrack.source, self.listen_callback, phrase_time_limit=7)

        self.thread = threading.Thread(target=self.listen)
        self.thread.start()

        self.audioTrack.putSubscription(conn.audio.subscribe())

    def listen(self):
        while self.running[0]:
            audio = self.recognizeAudioQueue.get()
            try:
                with open("microphone-results.wav", "wb") as f:
                    f.write(audio.get_wav_data())

                recognized_text, recognized_lang = recognize_whisper_api(audio_data=audio, openai=self.openai)
                print(recognized_lang, recognized_text)
                if recognized_text and recognized_lang:
                    self.textQueue.put_nowait((recognized_text, recognized_lang))

            except sr.UnknownValueError:
                print("Speech Recognition could not understand audio")
            except sr.RequestError as e:
                print("Could not request results from Speech Recognition service; {0}".format(e))

    def listen_callback(self, recognizer, audio):
        self.recognizeAudioQueue.put_nowait(audio)

    def close(self):
        self.stop_listening(wait_for_stop=False)
        self.audioTrack.close()
        self.running[0] = False
