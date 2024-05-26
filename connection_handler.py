from aiortc import RTCConfiguration, RTCIceServer
from rtcbot import RTCConnection
from turn_credentials import getTURNCredentials

class ConnectionHandler:
    ws = None
    robbetConn = None
    active_connections = []

    def __init__(self, request):
        if ConnectionHandler.ws and not ConnectionHandler.robbetConn:
            ConnectionHandler.robbetConn = RTCConnection()

        configuration = []
        if request.headers.get('X-Forwarded-For', None) != '::ffff:89.149.94.249':
            username, credential = getTURNCredentials()
            configuration.append(RTCIceServer(urls="stun:rob.bet:3478"))
            configuration.append(RTCIceServer(urls="turn:rob.bet:3478", username=username, credential=credential))
        self.conn = RTCConnection(rtcConfiguration=RTCConfiguration(configuration))

        # Perform cleanup when the connection is closed
        self.conn.onClose(self.close)

        # Add this connection to the list of active connections
        ConnectionHandler.active_connections.append(self)

        print("active_connections", len(ConnectionHandler.active_connections))

    def close(self):
        # Remove from list of active connections
        ConnectionHandler.active_connections.remove(self)

        if ConnectionHandler.robbetConn and len(ConnectionHandler.active_connections) == 0:
            ConnectionHandler.robbetConn.close()
            ConnectionHandler.robbetConn = None

        print("active_connections", len(ConnectionHandler.active_connections))

    async def getLocalDescription(self, clientOffer):
        if ConnectionHandler.robbetConn:
            videoSubscription = ConnectionHandler.robbetConn.video.subscribe()
            self.conn.video.putSubscription(videoSubscription)

            if not ConnectionHandler.robbetConn._hasRemoteDescription:
                localDescription = await ConnectionHandler.robbetConn.getLocalDescription()
                ConnectionHandler.ws.put_nowait(localDescription)
                robotResponse = await ConnectionHandler.ws.get()
                await ConnectionHandler.robbetConn.setRemoteDescription(robotResponse)

        # Pass the connection setup result
        return await self.conn.getLocalDescription(clientOffer)

    @staticmethod
    async def cleanup():
        # Close all active connections, making sure to use an array copy [:]
        # since closing removes the item from the array!
        for c in ConnectionHandler.active_connections[:]:
            await c.conn.close()
