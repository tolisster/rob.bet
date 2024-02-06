import asyncio
from phone_tone import PhoneTone
from connection_handler import ConnectionHandler
from call_pick_up import CallPickUp
from phone_producer import PhoneProducer
from openai import OpenAI
import queue

openai = OpenAI()

class CallConnectionHandler(ConnectionHandler):
    current = None
    phoneTone = None
    pickUpHandle = None

    def __init__(self, request, loop):
        #CallConnectionHandler.phoneTone = PhoneTone(PhoneTone.ringing_tone_style)

        super().__init__(request)

        #self.phoneToneSubscription = CallConnectionHandler.phoneTone.subscribe()
        #self.conn.audio.addTrack(subscription=self.phoneToneSubscription, sampleRate=16000)
        #self.webAudioSubscription = self.conn.audio.subscribe()
        #phoneSignal.speechRecognition.putSubscription(self.webAudioSubscription)
        CallConnectionHandler.current = self

        self.phoneTimerHandle = loop.call_later(60 * 5, lambda: self.conn.close())
        asyncio.create_task(self.pickUp())

    async def pickUp(self):
        #self.phoneToneClose()

        textQueue = queue.Queue()
        CallConnectionHandler.phoneProducer = PhoneProducer(openai=openai, textQueue=textQueue)
        self.phoneProducerSubscription = CallConnectionHandler.phoneProducer.subscribe()
        self.conn.audio.addTrack(subscription=self.phoneProducerSubscription, sampleRate=16000)

        self.pickUpHandle = CallPickUp(self.conn, openai, textQueue)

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
