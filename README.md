# Robbet

Robbet is an aiohttp and WebRTC application that connects a browser visitor to the Robbet robot or to an AI-assisted phone-style call experience.

The browser establishes a WebRTC connection through `/connect`, selects a preferred language, and can enable the camera and microphone for a live call. The Python server relays media and signaling, connects to a robot WebSocket when available, and serves the web assets on port 3000.

## Features

- WebRTC video and audio connections
- Live language selection, synchronized between call participants
- Optional robot relay through `/ws`
- Browser geolocation data reporting
- TURN/STUN credential generation
- AI-generated phone call audio and transcription support
- Busy-tone and ringing-tone call states
- Web Share API support

## Project layout

- `app.py` - aiohttp server, WebSocket robot relay, and HTTP routes
- `app.js` - browser WebRTC setup, call controls, and language selection
- `index.html` - main web interface
- `styles.css` - web interface styles
- `in-browser-language.js` - browser language metadata
- `connection_handler.py` - standard WebRTC connection handling
- `call_connection_handler.py` - AI-assisted call handling
- `busy_connection_handler.py` - busy-tone handling
- `turn_credentials.py` - ephemeral TURN credential generation

The server imports `rtcbot` and assumes a sibling checkout is available at `../rtcbot`. It also uses `/home/artemy/data/robbet` for call recordings and generated call data.

## Requirements

- Python 3.8 or newer
- A working `rtcbot` checkout at `../rtcbot`
- An OpenAI API key
- A TURN/STUN server configured for `rob.bet:3478`
- Camera and microphone access for call mode
- Platform audio, serial, and hardware dependencies required by the Python modules

Install the declared Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set the required environment variables:

```bash
export OPENAI_API_KEY="..."
export TURN_SECRET="..."
```

`TURN_SECRET` is used to generate temporary TURN credentials. The application raises an error if it is missing while creating a non-exempt connection.

Local-network clients are detected automatically in `10.0.0.0/8`, `172.16.0.0/12`,
`192.168.0.0/16`, loopback, and IPv6 private/link-local ranges. The server's
current public IPv4 address is also detected dynamically through
`https://api.ipify.org` and refreshed every five minutes.

For additional fixed public IPs, set:

```bash
export LOCAL_CLIENT_IPS="89.149.94.239,203.0.113.10"
```

### Dynamic Porkbun DNS

Set the Porkbun credentials and run the updater periodically:

```bash
export PORKBUN_API_KEY="..."
export PORKBUN_SECRET_API_KEY="..."
export PORKBUN_DOMAIN="rob.bet"
export PORKBUN_SUBDOMAIN="@,dub"
python3 update_porkbun_dns.py
```

For automatic updates, add a cron entry:

```cron
*/5 * * * * cd /home/artemy/source/repos/rob.bet && /usr/bin/python3 update_porkbun_dns.py >> /tmp/robbet-dns.log 2>&1
```

## Running

Start the server from this repository directory:

```bash
python app.py
```

The application listens on `http://localhost:3000`.

For HTTPS or remote access, expose the app through a reverse proxy or another HTTPS-enabled server. Modern browsers require secure contexts to expose camera and microphone access.

## Robot connection

A robot client may connect to `/ws`. The first robot connection is stored by `ConnectionHandler` and reused for browser media relay. If the robot disconnects, its RTC connection is closed.

WebRTC negotiation for browser connections is handled by `POST /connect`.

## Call behavior

The call button opens the browser's media devices and starts a WebRTC call. The server:

- returns a busy-tone connection if a call is already active
- starts a ringing tone for a new call
- switches to the AI call pipeline after the pickup delay
- records call output under `/home/artemy/data/robbet/YYYYMMDD/YYYYMMDD-HHMMSS`

The call pipeline may use OpenAI, speech recognition, audio playback, video frames, serial hardware, or local audio devices depending on the installed modules and host configuration.
