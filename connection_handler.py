from aiortc import RTCConfiguration, RTCIceServer
from rtcbot import RTCConnection, CVCamera
from turn_credentials import getTURNCredentials

class ConnectionHandler:
    camera = None
    active_connections = []

    def __init__(self):
        if not ConnectionHandler.camera:
            ConnectionHandler.camera = CVCamera()

        username, credential = getTURNCredentials()
        self.conn = RTCConnection(rtcConfiguration=RTCConfiguration([
            RTCIceServer(urls="stun:rob.bet:3478"),
            RTCIceServer(urls="turn:rob.bet:3478",
                        username=username, credential=credential)
        ]))

        self.videoSubscription = ConnectionHandler.camera.subscribe()
        self.conn.video.putSubscription(self.videoSubscription)

        # Perform cleanup when the connection is closed
        self.conn.onClose(self.close)

        # Add this connection to the list of active connections
        ConnectionHandler.active_connections.append(self)

        print("active_connections", len(ConnectionHandler.active_connections))

    def close(self):
        ConnectionHandler.camera.unsubscribe(self.videoSubscription)

        # Remove from list of active connections
        ConnectionHandler.active_connections.remove(self)

        if ConnectionHandler.camera and len(ConnectionHandler.active_connections) == 0:
            ConnectionHandler.camera.close()
            ConnectionHandler.camera = None

        print("active_connections", len(ConnectionHandler.active_connections))

    async def getLocalDescription(self, clientOffer):
        # Pass the connection setup result
        return await self.conn.getLocalDescription(clientOffer)

    @staticmethod
    async def cleanup():
        # Close all active connections, making sure to use an array copy [:]
        # since closing removes the item from the array!
        for c in ConnectionHandler.active_connections[:]:
            await c.conn.close()
