import threading
import logging
import speech_recognition as sr
import av
import numpy as np
import fractions

from rtcbot.base import ThreadedSubscriptionConsumer, SubscriptionClosed


class AudioTrack(ThreadedSubscriptionConsumer):
    _log = logging.getLogger("robbet.speech_recognition")

    def __init__(self):
        super().__init__()
        rate = 16_000  # Whisper has a sample rate of 16000
        self._sampleRate = 48000
        audio_format = 's16'
        sample_width = av.AudioFormat(audio_format).bytes
        self.resampler = av.AudioResampler(format=audio_format, layout='mono', rate=rate)
        self.source = WebRTCSource(sample_rate=rate, sample_width=sample_width)

    def _consumer(self):
        self._log.info("Using speech recognition")
        self._setReady(True)
        while not self._shouldClose:
            try:
                data = self._get()
                self._log.debug("Received sample shape %s", data.shape)

                data = (np.clip(data, -1, 1) * 32768).astype(np.int16)
                out_frame = av.AudioFrame.from_ndarray(
                    data.reshape(1, -1), format="s16", layout=str(data.shape[1]) + "c"
                )

                # Use the sample rate for the base clock
                out_frame.sample_rate = self._sampleRate
                out_frame.time_base = fractions.Fraction(1, self._sampleRate)

                out_frames = self.resampler.resample(out_frame)

                for frame in out_frames:
                    self.source.stream.write(frame)
            except SubscriptionClosed:
                break
            except:
                self._log.exception("Error while trying to speech recognition")

        self.source.stream.stop = True
        self.source.stream.event.set()
        self._setReady(False)
        self._log.info("Ended speech recognition")

class WebRTCSource(sr.AudioSource):
    def __init__(self, sample_rate=None, chunk_size=1024, sample_width=4):
        # Those are the only 4 properties required by the recognizer.listen method
        self.SAMPLE_RATE = sample_rate  # sampling rate in Hertz
        self.CHUNK = chunk_size  # number of frames stored in each buffer
        self.SAMPLE_WIDTH = sample_width  # size of each sample

    def __enter__(self):
        self.stream = WebRTCSource.MicrophoneStream()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        pass

    class MicrophoneStream(object):
        def __init__(self):
            self.stream = av.AudioFifo()
            self.event = threading.Event()
            self.stop = False

        def write(self, frame: av.AudioFrame):
            assert type(frame) is av.AudioFrame, "Tried to write something that is not AudioFrame"
            self.stream.write(frame=frame)
            self.event.set()

        def read(self, size) -> bytes:
            frames: av.AudioFrame = self.stream.read(size)

            # while no frame, wait until some is written using an event
            while frames is None:
                self.event.wait()

                if self.stop:
                    return bytearray()

                self.event.clear()
                frames = self.stream.read(size)

            # convert the frame to bytes
            data: np.ndarray = frames.to_ndarray()
            return data.tobytes()
