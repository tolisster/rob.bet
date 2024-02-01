import time
import asyncio
import logging
import numpy as np

from rtcbot.base import ThreadedSubscriptionProducer

style_formats = {
    'busy_tone_style_format': [.6, .6],
    'ringing_tone_style_format': [1, 4],
}

def find_index_at_time(time, time_intervals):
    total_time = sum(time_intervals)
    current_time = 0

    for index, interval in enumerate(time_intervals):
        current_time += interval
        if time % total_time <= current_time:
            return index

class PhoneTone(ThreadedSubscriptionProducer):
    _log = logging.getLogger("robbet.phone_tone")

    busy_tone_style = 'busy_tone_style_format'
    ringing_tone_style = 'ringing_tone_style_format'

    def __init__(self, style):
        self.style = style
        super().__init__(defaultSubscriptionType=asyncio.Queue, logger=self._log)

    def _producer(self):
        self._log.info("Using Phone Tone")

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

            # Calculate time since start
            current_time = time.time()
            elapsed_time = current_time - start_time

            index = find_index_at_time(elapsed_time, style_formats[self.style])

            # Determine whether to generate tone or pause
            is_tone = index % 2 == 0
            # Generate tone or zero-padded chunk
            if is_tone:
                t = np.arange(chunk_size) + offset
                data = 0.1 * np.sin(2 * np.pi * 425 / sample_rate * t)
                offset += chunk_size
                data = np.reshape(data, (len(data), 1))
            else:
                data = np.zeros((chunk_size, 1))

            #data = np.random.normal(0, 0.01, chunk_size)
            #data = np.reshape(data, (chunk_size, 1))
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
        self._log.info("Ended Phone Tone")
