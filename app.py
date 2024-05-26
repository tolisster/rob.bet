from aiohttp import web
import asyncio
import logging

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

logging.basicConfig(level=logging.WARNING)

routes = web.RouteTableDef()

import sys
sys.path.append("../rtcbot")

from rtcbot import Websocket, getRTCBotJS
from connection_handler import ConnectionHandler
from busy_connection_handler import BusyConnectionHandler
from call_connection_handler import CallConnectionHandler
from connection_handler import ConnectionHandler
from turn_credentials import getTURNCredentials

@routes.get("/ws")
async def websocket(request):
    ConnectionHandler.ws = Websocket(request)
    print("Robot Connected")
    await ConnectionHandler.ws  # Wait until the websocket closes
    if ConnectionHandler.robbetConn:
        ConnectionHandler.robbetConn.close()
        ConnectionHandler.robbetConn = None
    print("Robot disconnected")
    return ConnectionHandler.ws.ws

@routes.post("/connect")
async def connect(request):
    data = await request.json()
    if "call" in data and data["call"]:
        if CallConnectionHandler.current:
            conn = BusyConnectionHandler(request=request, loop=loop)
        else:
            conn = CallConnectionHandler(request=request, language=data["lang"] if "lang" in data else None, loop=loop)
    else:
        conn = ConnectionHandler(request=request)
    serverResponse = await conn.getLocalDescription(data["offer"])
    return web.json_response(serverResponse)

@routes.get("/")
async def index(request):
    ip = request.headers.get('X-Forwarded-For', None)
    with open("index.html", "r") as f, open("../Robbet/gtag.html", "r") as gtagf:
        html = f.read().replace('<!-- gtag -->', '' if ip == '::ffff:89.149.94.249' else gtagf.read())
        return web.Response(content_type="text/html", text=html)

@routes.get("/i")
async def i(request):
    ip = request.headers.get('X-Forwarded-For', None)
    user_agent = request.headers.get('User-Agent')
    print("i", ip, user_agent)
    return web.json_response({})

@routes.post("/i")
async def i(request):
    data = await request.json()
    ip = request.headers.get('X-Forwarded-For', None)
    print("i", ip, data)
    return web.json_response({})

@routes.get("/styles.css")
async def stylescss(request):
    with open("styles.css", "r") as f:
        return web.Response(content_type="text/css", text=f.read())

@routes.get("/rtcbot.js")
async def rtcbotjs(request):
    return web.Response(content_type="application/javascript", text=getRTCBotJS())

@routes.get("/app.js")
async def appjs(request):
    with open("app.js", "r") as f, open("in-browser-language.js", "r") as iblf:
        content = f.read()
        if request.headers.get('X-Forwarded-For', None) != '::ffff:89.149.94.249':
            username, credential = getTURNCredentials()
            content = content.replace("username = 'robbet'", f"username = '{username}'")
            content = content.replace("credential = ''", f"credential = '{credential}'")
        content = iblf.read() + content
        return web.Response(content_type="application/javascript", text=content)

async def cleanup(app=None):
    await ConnectionHandler.cleanup()
    if ConnectionHandler.ws is not None:
        c = ConnectionHandler.ws.close()
        if c is not None:
            await c

app = web.Application()
app.add_routes(routes)
app.on_shutdown.append(cleanup)
web.run_app(app, loop=loop, port=3000)