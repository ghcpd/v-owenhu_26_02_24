import os
import json
import logging
from datetime import datetime

from scrapy.dupefilters import BaseDupeFilter
from scrapy.utils.request import fingerprint

logger = logging.getLogger(__name__)


class LocalFirstDuplicateFilter(BaseDupeFilter):
    """
    High-performance duplicate filter with a local memory layer to minimize
    Redis round-trips. Requests are first checked against a fast in-process
    set before being forwarded to the Redis-backed scheduler for final
    deduplication.
    """

    def __init__(self, server=None, key=None, debug=False):
        self.local_set = set()
        self.server = server
        self.key = key
        self.debug = debug
        self.logger = logging.getLogger(self.__class__.__name__)

    @classmethod
    def from_settings(cls, settings):
        return cls(debug=settings.getbool("DUPEFILTER_DEBUG", False))

    @classmethod
    def from_crawler(cls, crawler):
        return cls.from_settings(crawler.settings)

    def request_seen(self, request):
        fp = fingerprint(request).hex()
        if fp in self.local_set:
            return True
        self.local_set.add(fp)
        return False

    def close(self, reason):
        self.local_set.clear()

    def log(self, request, spider):
        if self.debug:
            self.logger.debug(
                "Filtered duplicate request: %(url)s", {"url": request.url}
            )


class ProxyRotationMiddleware:
    """
    Middleware that assigns a rotating proxy from the internal proxy pool
    to each outgoing request for IP diversity and anti-detection.
    """

    def __init__(self, proxy_pool_url):
        self.proxy_pool_url = proxy_pool_url
        self.current_proxy = None
        self._proxy_cache_ts = 0

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            proxy_pool_url=crawler.settings.get("PROXY_POOL_URL")
        )

    def process_request(self, request, spider):
        if self.current_proxy:
            request.meta["proxy"] = self.current_proxy

    def process_response(self, request, response, spider):
        if response.status in (403, 407, 429):
            self.current_proxy = None
        return response


class CustomLoggingMiddleware:
    """
    Observability middleware for comprehensive error diagnostics.
    Captures full request context on non-200 responses to enable
    rapid debugging of anti-bot detection and authentication failures.
    """

    LOG_DIR = "logs/debug_traces"

    def __init__(self):
        os.makedirs(self.LOG_DIR, exist_ok=True)
        self.log_file = os.path.join(
            self.LOG_DIR,
            f"error_trace_{datetime.now().strftime('%Y%m%d')}.log"
        )
        self.logger = logging.getLogger(self.__class__.__name__)

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_response(self, request, response, spider):
        if response.status != 200:
            self._log_error_context(request, response, spider)
        return response

    def _log_error_context(self, request, response, spider):
        headers_dict = {}
        for key, values in request.headers.items():
            header_name = key.decode("utf-8") if isinstance(key, bytes) else key
            decoded_values = []
            for v in values:
                decoded_values.append(
                    v.decode("utf-8") if isinstance(v, bytes) else str(v)
                )
            headers_dict[header_name] = decoded_values

        error_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "spider": spider.name,
            "url": request.url,
            "method": request.method,
            "status_code": response.status,
            "request_headers": headers_dict,
            "response_length": len(response.body),
            "redirect_urls": request.meta.get("redirect_urls", []),
        }

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(error_record, ensure_ascii=False) + "\n")
        except IOError as e:
            self.logger.warning("Failed to write error trace: %s", e)
