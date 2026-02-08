import base64
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode
from wsgiref.handlers import format_date_time
from datetime import datetime
from time import mktime

class XFAuth:
    def __init__(self, app_id, api_key, api_secret):
        self.app_id = app_id
        self.api_key = api_key
        self.api_secret = api_secret

    def create_url(self, url, method="GET"):
        """
        Generate the authenticated URL for Xunfei Websocket API.
        """
        # Parse the URL to get host and path
        from urllib.parse import urlparse
        u = urlparse(url)
        host = u.hostname
        path = u.path

        # Generate Date
        now = datetime.now()
        date = format_date_time(mktime(now.timetuple()))

        # Generate Signature
        signature_origin = "host: {}\ndate: {}\n{} {} HTTP/1.1".format(host, date, method, path)
        signature_sha = hmac.new(self.api_secret.encode('utf-8'), signature_origin.encode('utf-8'),
                                 digestmod=hashlib.sha256).digest()
        signature_sha = base64.b64encode(signature_sha).decode(encoding='utf-8')

        authorization_origin = "api_key=\"%s\", algorithm=\"%s\", headers=\"%s\", signature=\"%s\"" % (
            self.api_key, "hmac-sha256", "host date request-line", signature_sha)
        
        authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode(encoding='utf-8')

        # Combine parameters
        v = {
            "authorization": authorization,
            "date": date,
            "host": host
        }
        
        return url + '?' + urlencode(v)
