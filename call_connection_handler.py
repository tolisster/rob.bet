import asyncio
from phone_tone import PhoneTone
from connection_handler import ConnectionHandler
from call_pick_up import CallPickUp
from phone_producer import PhoneProducer
from openai import OpenAI
import queue, threading

openai = OpenAI()

class CallConnectionHandler(ConnectionHandler):
    current = None
    phoneTone = None
    pickUpHandle = None

    def __init__(self, request, language, loop):
        self.language = language
        #CallConnectionHandler.phoneTone = PhoneTone(PhoneTone.ringing_tone_style)

        super().__init__(request)

        #self.phoneToneSubscription = CallConnectionHandler.phoneTone.subscribe()
        #self.conn.audio.addTrack(subscription=self.phoneToneSubscription, sampleRate=16000)
        #self.webAudioSubscription = self.conn.audio.subscribe()
        #phoneSignal.speechRecognition.putSubscription(self.webAudioSubscription)
        CallConnectionHandler.current = self

        self.phoneTimerHandle = loop.call_later(60 * 5, lambda: self.conn.close())
        asyncio.create_task(self.pickUp())

    def onMessage(self, msg):
        if msg["command"] == "lang":
            self.language = msg["lang"]
            self.phoneProducer.language = self.language
            self.pickUpHandle.language = self.language

    async def pickUp(self):
        #self.phoneToneClose()

        textQueue = queue.Queue()
        speechToAudioEvent = threading.Event()
        CallConnectionHandler.phoneProducer = PhoneProducer(openai=openai, textQueue=textQueue, speechToAudioEvent=speechToAudioEvent, language=self.language)
        self.phoneProducerSubscription = CallConnectionHandler.phoneProducer.subscribe()
        self.conn.audio.addTrack(subscription=self.phoneProducerSubscription, sampleRate=16000)

        self.pickUpHandle = CallPickUp(self.conn, openai, textQueue, speechToAudioEvent, self.language)
        self.conn.subscribe(self.onMessage)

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
            self.phoneToneClose()

        CallConnectionHandler.current = None

        super().close()
        print("Call Phone Tone Closed")
