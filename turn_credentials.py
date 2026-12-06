import hashlib
import hmac
import base64
import os
from time import time


def getTURNCredentials():
    user = 'robbet'
    secret = os.environ.get('TURN_SECRET')
    if not secret:
        raise RuntimeError('TURN_SECRET environment variable is required')

    ttl = 24 * 3600 # Time to live
    timestamp = int(time()) + ttl
    username = str(timestamp) + ':' + user
    dig = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    credential = base64.b64encode(dig).decode()
    return username, credential
