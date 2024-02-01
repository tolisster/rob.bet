import hashlib
import hmac
import base64
from time import time


def getTURNCredentials():
    user = 'robbet'
    secret = '__REMOVED_TURN_SECRET__'

    ttl = 24 * 3600 # Time to live
    timestamp = int(time()) + ttl
    username = str(timestamp) + ':' + user
    dig = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    credential = base64.b64encode(dig).decode()
    return username, credential
