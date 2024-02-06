import asyncio
from phone_tone import PhoneTone
from connection_handler import ConnectionHandler

class BusyConnectionHandler(ConnectionHandler):
    phoneTone = None

    def __init__(self, request, loop):
        if not BusyConnectionHandler.phoneTone:
            BusyConnectionHandler.phoneTone = PhoneTone(PhoneTone.busy_tone_style)

        super().__init__(request)

        self.phoneToneSubscription = BusyConnectionHandler.phoneTone.subscribe()
        self.conn.audio.addTrack(subscription=self.phoneToneSubscription, sampleRate=16000)

        self.phoneTimerHandle = loop.call_later(10, lambda: asyncio.create_task(self.hangUp()))

    async def hangUp(self):
        #self.conn.put_nowait({ "command": "hangUp" })
        self.conn.close()
        print("Hung Up")

    def close(self):
        self.phoneTimerHandle.cancel()

        BusyConnectionHandler.phoneTone.unsubscribe(self.phoneToneSubscription)

        super().close()

        if not any(isinstance(c, BusyConnectionHandler) for c in ConnectionHandler.active_connections):
            BusyConnectionHandler.phoneTone.close()
            BusyConnectionHandler.phoneTone = None
            print("Busy Phone Tone Closed")
