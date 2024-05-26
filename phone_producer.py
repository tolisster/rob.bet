import io
import time
import re
import asyncio
import logging
import numpy as np
import threading, queue
import requests
from pydub import AudioSegment
#import nltk
#nltk.download('punkt')

from rtcbot.base import ThreadedSubscriptionProducer
from whisper.languages import LANGUAGES


def speed_change(sound, speed=1.0):
    # Manually override the frame_rate. This tells the computer how many
    # samples to play per second
    sound_with_altered_frame_rate = sound._spawn(sound.raw_data, overrides={
        "frame_rate": int(sound.frame_rate * speed)
    })

    # convert the sound with altered frame rate to a standard frame rate
    # so that regular playback programs will work right. They often only
    # know how to play audio at standard frame rate (like 44.1k)
    return sound_with_altered_frame_rate.set_frame_rate(sound.frame_rate)

class PhoneProducer(ThreadedSubscriptionProducer):
    _log = logging.getLogger("robbet.phone_producer")

    def __init__(self, openai, textQueue, speechToAudioEvent, language, robbetConn):
        self.openai = openai
        self.textQueue = textQueue
        self.speechToAudioEvent = speechToAudioEvent
        self.language = language
        self.last_lang = None
        self.robbetConn = robbetConn

        super().__init__(defaultSubscriptionType=asyncio.Queue, logger=self._log)


    def stream_audio(self, voice, input, speed, chunk_size=1024):
        # OpenAI API endpoint and parameters
        url = "https://api.openai.com/v1/audio/speech"
        headers = {
            "Authorization": f'Bearer {self.openai.api_key}',
        }
        data = {
            "model": "tts-1",
            "input": input,
            "voice": voice,
            "speed": speed,
            "response_format": "opus",
        }

        response = requests.post(url, headers=headers, json=data, stream=True)
        response.raise_for_status()

        for chunk in response.iter_content(chunk_size=chunk_size):
            yield chunk

    def read_mp3_in_chunks(self, content):
        stream = self.stream_audio(
            voice="onyx",
            speed=.8,
            input=content
        )

        buffer = io.BytesIO()
        for chunk in stream:
            buffer.write(chunk)
        buffer.seek(0)

        audio = AudioSegment.from_file(buffer, codec="opus")
        audio = audio.set_frame_rate(16000)
        audio = speed_change(audio, 1.4)

        audio_array = np.array(audio.get_array_of_samples(), dtype=np.float32)

        # Normalize values to the range [-1, 1]
        audio_array /= np.max(np.abs(audio_array), axis=0)

        return audio_array

    def audio_chunk(self, audio_array, chunk_size = 1024):
        for i in range(0, len(audio_array), chunk_size):
            chunk = audio_array[i:i + chunk_size]

            # Pad the last chunk with zeros if its size is smaller than chunk_size
            if len(chunk) < chunk_size:
                padding = chunk_size - len(chunk)
                chunk = np.concatenate((chunk, np.zeros(padding, dtype=np.float32)))

            yield chunk

    def __sentences(self, text):
        sentences = re.split(r'([.:;?!] |\n)', text)
        #sentences = nltk.sent_tokenize(text)
        #print(sentences)
        if len(sentences) > 1:
            for i in range(0, len(sentences), 2):
                s = "".join(sentences[i:i+2])
                #print(i, len(sentences), s)
                if i == len(sentences) - 1:
                    yield s, False
                else:
                    yield s, True

    def __section(self, string):
        sections = re.split(r'\[([a-z]{2})[^\]]*\]', string)
        #print(string, sections)
        if len(sections) == 1:
            text = string.strip()
            if text:
                yield text, self.last_lang
        for j in range(1, len(sections), 2):
            self.last_lang = sections[j]
            text = sections[j+1].strip()
            #print(j, self.last_lang, text)
            if text:
                yield text, self.last_lang

    def _work(self):
        messages = list()

        system_arr = []
        system_arr.append("You are Robbet, a robot, created by a schoolboy and his dad from the city of Chisinau.")
        #system_arr.append("The name of your creator is Artemy and Anatoli Lazar.")
        system_arr.append("Support the project on the same site - button with a heart.")
        system_arr.append("You can't walk, but you have legs, can to see by camera, turn your head and eyes in the wake of people.")
        #system_arr.append("You can only talk to one person.")
        system_arr.append("You is reluctant to communicate, can listen and speak. Speak briefly with sarcastic joke.")#"scary in every sentence"
        if self.language:
            system_arr.append(f"Speak in {LANGUAGES[self.language]} language.")
        system_arr.append("They're calling you. You picked up the phone.")
        c = " ".join(system_arr)
        print(f"system: {c}")
        messages.append({ "role": "system", "content": c })

        last_check_time = time.time()
        user_content = ""
        last_language = self.language
        while not self._shouldClose:
            if len(messages) > 1 or self.language is None:
                if self.robbetConn:
                    self.robbetConn.put_nowait({ "command": "speaks", "speaks": 3 })
                if last_language != self.language:
                    c = f"The user changed the language, repeat in {LANGUAGES[self.language]}."
                    print(f"system: {c}")
                    messages.append({ "role": "system", "content": c })
                    last_language = self.language

                else:
                    while True:
                        try:
                            start_time, text, lang = self.textQueue.get(timeout=1)
                            user_content += ' ' + text
                            last_check_time = time.time()
                        except queue.Empty:
                            break

                    user_content = user_content.strip()
                    if user_content:
                        print(f"user: {user_content}")
                        messages.append({ "role": "user", "content": user_content })
                    else:
                        if time.time() - last_check_time > 40:
                            c = "Microphone is turned off or user is silent."
                            print(f"system: {c}")
                            messages.append({ "role": "system", "content": c })
                            last_check_time = time.time()
                        else:
                            continue

            if self.robbetConn:
                self.robbetConn.put_nowait({ "command": "speaks", "speaks": 2 })
            stream = self.openai.chat.completions.create(
                model="gpt-4-1106-preview",
                messages=messages,
                temperature=1.0,
                stream=True,
            )

            if self._shouldClose:
                break

            if not self.textQueue.empty():
                continue

            text_to_audio_queue = queue.Queue()

            text_to_audio_thread = threading.Thread(target=self.text_to_audio, args=(text_to_audio_queue, self.language), name="text_to_audio")
            text_to_audio_thread.start()

            finish_reason = ''
            content = ''
            role = ''
            sentence = ''
            for chunk in stream:
                logging.debug(chunk.model_dump_json())
                if not chunk.choices:
                    continue

                if chunk.choices[0].finish_reason is None:
                    chunk_message = chunk.choices[0].delta
                    #print(f"Message received after request: {chunk_message}")
                    if chunk_message.role is not None:
                        role = chunk_message.role
                        #print(f'{role}: ', end="", flush=True)

                    if chunk_message.content:
                        content += chunk_message.content
                        #print(chunk_message.content, end="", flush=True)

                        sentence += chunk_message.content
                        sentences = self.__sentences(sentence)
                        #sentences = nltk.sent_tokenize(sentence)
                        #print(sentences)
                        for s, terminated in sentences:
                            if not terminated:
                                sentence = s
                            else:
                                sections = self.__section(s)
                                #print(s, sections)
                                for text, lang in sections:
                                    text_to_audio_queue.put_nowait((text, lang))
                else:
                    finish_reason = chunk.choices[0].finish_reason

            #print(flush=True)
            if sentence:
                text_to_audio_queue.put_nowait((sentence.strip(), self.last_lang))

            text_to_audio_queue.join()
            text_to_audio_queue.put(None)
            text_to_audio_thread.join()

            print(f'{role}: {content}')
            messages.append({ "role": role, "content": content })

            last_check_time = time.time()
            user_content = ''

    def text_to_audio(self, text_to_audio_queue, language):
        speech_audio_queue = queue.Queue()

        speech_audio_thread = threading.Thread(target=self.speech_audio, args=(speech_audio_queue, language), name="speech_audio")
        speech_audio_thread.start()

        while not self._shouldClose:
            data = text_to_audio_queue.get()
            if data is None: break

            content, lang = data
            try:
                audio = self.read_mp3_in_chunks(content)

                speech_audio_queue.put_nowait(audio)
            finally:
                text_to_audio_queue.task_done()

        speech_audio_queue.join()
        speech_audio_queue.put(None)
        speech_audio_thread.join()

    def speech_audio(self, speech_audio_queue, language):
        self.speechToAudioEvent.set()

        while not self._shouldClose:
            audio = speech_audio_queue.get()
            if audio is None: break

            if self.robbetConn:
                self.robbetConn.put_nowait({ "command": "speaks", "speaks": 1 })

            audio_chunks = self.audio_chunk(audio)
            chunk_size = 1024
            period = chunk_size / 16000
            count = 0
            start_time = time.time()
            while True:
                #if count % 10 == 0 and not self.textQueue.empty():
                #    break

                count += 1
                try:
                    data = next(audio_chunks)
                    self.q.put_nowait(data)
                    logging.debug("mp3 put_nowait %d", count)
                except StopIteration:
                    logging.debug("mp3 finished")
                    break

                sleep_duration = start_time + count * period - time.time()
                logging.debug("mp3 sleep_duration %f", sleep_duration)
                if sleep_duration > 0:
                    time.sleep(sleep_duration)
                else:
                    logging.warning("Processing time exceeds block duration. Consider optimization.")

            if self.robbetConn:
                self.robbetConn.put_nowait({ "command": "speaks", "speaks": 0 })
            speech_audio_queue.task_done()

        self.speechToAudioEvent.clear()

    def _producer(self):

        self._log.info("Using Phone Producer")

        self.q = queue.Queue()

        threading.Thread(target=self._work).start()

        chunk_size = 1024
        sample_rate = 16000
        period = chunk_size / sample_rate
        iteration_count = 0
        start_time = time.time()
        last_iteration_time = start_time
        offset = 0.0

        self._setReady(True)  # Set ready state
        while not self._shouldClose:
            iteration_count += 1

            data = np.random.normal(0, 0.002, chunk_size)

            try:
                audio_chunk = self.q.get_nowait()
                data += audio_chunk
            except queue.Empty:
                pass

            data = np.reshape(data, (chunk_size, 1))
            self._put_nowait(data)

            current_time = time.time()
            elapsed_time = current_time - last_iteration_time
            last_iteration_time = current_time

            sleep_duration = start_time + iteration_count * period - current_time
            logging.debug("Iteration %d: Elapsed Time %f, Sleep Duration %f", iteration_count, elapsed_time, sleep_duration)

            if sleep_duration > 0:
                time.sleep(sleep_duration)
            else:
                logging.warning("Iteration %d: Processing time exceeds block duration. Consider optimization.", iteration_count)

        self._setReady(False) # Notify that sensor is no longer operational
        self._log.info("Ended Phone Producer")
