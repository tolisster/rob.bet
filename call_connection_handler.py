import time
import asyncio
from phone_tone import PhoneTone
from connection_handler import ConnectionHandler
from call_pick_up import CallPickUp
from phone_producer import PhoneProducer
from openai import OpenAI
import queue, threading
from pathlib import Path


openai = OpenAI()

class CallConnectionHandler(ConnectionHandler):
    current = None
    phoneTone = None
    pickUpHandle = None
    robbetQueue = asyncio.Queue()

    def __init__(self, request, language, loop):
        date_str = time.strftime("%Y%m%d")
        time_str = time.strftime("%Y%m%d-%H%M%S")
        self.output_path = Path("/home/artemy/data/robbet") / date_str / time_str
        self.output_path.mkdir(parents=True, exist_ok=True)

        self.language = language
        CallConnectionHandler.phoneTone = PhoneTone(PhoneTone.ringing_tone_style)

        super().__init__(request)

        self.phoneToneSubscription = CallConnectionHandler.phoneTone.subscribe()
        self.conn.audio.addTrack(subscription=self.phoneToneSubscription, sampleRate=16000)
        #self.webAudioSubscription = self.conn.audio.subscribe()
        #phoneSignal.speechRecognition.putSubscription(self.webAudioSubscription)
        CallConnectionHandler.current = self

        self.phoneTimerHandle = loop.call_later(60 * 5, lambda: self.conn.close())
        self.pickPhoneTimerHandle = loop.call_later(5, lambda: asyncio.create_task(self.pickUp()))

    def onMessage(self, msg):
        if msg["command"] == "lang":
            self.language = msg["lang"]
            self.phoneProducer.language = self.language
            self.pickUpHandle.language = self.language

    async def pickUp(self):
        self.phoneToneClose()

        textQueue = queue.Queue()
        speechToAudioEvent = threading.Event()
        CallConnectionHandler.phoneProducer = PhoneProducer(openai=openai, textQueue=textQueue, speechToAudioEvent=speechToAudioEvent, language=self.language, robbetConn=ConnectionHandler.robbetConn, output_path=self.output_path)
        self.phoneProducerSubscription = CallConnectionHandler.phoneProducer.subscribe()
        self.conn.audio.putSubscription(self.phoneProducerSubscription)

        self.pickUpHandle = CallPickUp(self.conn, openai, textQueue, speechToAudioEvent, self.language, self.output_path)
        self.conn.subscribe(self.onMessage)

        asyncio.ensure_future(self.receiver())

    async def receiver(self):
        frame_rate = 1
        prev = 0
        while not self.conn.closed:
            frame = await self.conn.video.get()
            time_elapsed = time.time() - prev
            if time_elapsed > 1. / frame_rate:
                prev = time.time()
                self.robbetQueue.put_nowait(frame)

    def phoneToneClose(self):
        CallConnectionHandler.phoneTone.unsubscribe(self.phoneToneSubscription)
        CallConnectionHandler.phoneTone.close()
        CallConnectionHandler.phoneTone = None

    def close(self):
        if self.pickUpHandle:
            self.pickUpHandle.close()
            CallConnectionHandler.phoneProducer.unsubscribe(self.phoneProducerSubscription)
            CallConnectionHandler.phoneProducer.close()
            CallConnectionHandler.phoneProducer = None
        else:
            self.phoneTimerHandle.cancel()
            self.pickPhoneTimerHandle.cancel()
            self.phoneToneClose()

        CallConnectionHandler.current = None

        super().close()
        print("Call Phone Tone Closed")

    async def getLocalDescription(self, clientOffer):
        if ConnectionHandler.robbetConn:
            ConnectionHandler.robbetConn.video.putSubscription(CallConnectionHandler.robbetQueue)

        return await super().getLocalDescription(clientOffer)
