import time
import logging
from urllib.parse import urljoin

import requests
import scrapy
from scrapy_redis.spiders import RedisSpider

from alpha_retail_spider.items import ProductItemLoader

logger = logging.getLogger(__name__)


class AlphaRetailSpider(RedisSpider):
    """
    Distributed product spider for retail price monitoring.
    Consumes start URLs from a Redis queue and extracts structured
    product data using precise DOM-path selectors.
    """

    name = "alpha_retail"
    redis_key = "alpha_retail:start_urls"

    custom_settings = {
        "DOWNLOAD_DELAY": 0.5,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 8,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._auth_token = None
        self._token_expiry = 0
        self._token_endpoint = None

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider._token_endpoint = crawler.settings.get("AUTH_TOKEN_ENDPOINT")
        return spider

    def _refresh_auth_token(self):
        current_time = time.time()
        if self._auth_token and current_time < self._token_expiry:
            return self._auth_token

        logger.info("Refreshing authentication token from %s", self._token_endpoint)
        try:
            resp = requests.post(
                self._token_endpoint,
                json={"grant_type": "client_credentials"},
                timeout=10,
            )
            resp.raise_for_status()
            token_data = resp.json()
            self._auth_token = token_data["access_token"]
            self._token_expiry = current_time + token_data.get("expires_in", 3600) - 60
            logger.info("Auth token refreshed successfully, expires in %ds",
                        token_data.get("expires_in", 3600))
        except requests.RequestException as e:
            logger.error("Token refresh failed: %s. Retrying in 5s...", e)
            time.sleep(5)
            return self._refresh_auth_token()

        return self._auth_token

    def _validate_proxy(self, proxy_url):
        try:
            check = requests.get(
                "https://httpbin.org/ip",
                proxies={"http": proxy_url, "https": proxy_url},
                timeout=8,
            )
            if check.status_code == 200:
                detected_ip = check.json().get("origin", "unknown")
                logger.debug("Proxy %s validated, external IP: %s",
                             proxy_url, detected_ip)
                return True
        except requests.RequestException:
            logger.warning("Proxy validation failed for %s", proxy_url)
        return False

    def make_request_from_data(self, data):
        url = data.decode("utf-8") if isinstance(data, bytes) else data
        token = self._refresh_auth_token()
        return scrapy.Request(
            url=url,
            callback=self.parse,
            headers={"Authorization": f"Bearer {token}"},
            dont_filter=False,
        )

    def parse(self, response):
        if response.status == 401:
            self._auth_token = None
            token = self._refresh_auth_token()
            yield response.request.replace(
                headers={"Authorization": f"Bearer {token}"}
            )
            return

        if response.meta.get("proxy"):
            proxy = response.meta["proxy"]
            if not self._validate_proxy(proxy):
                logger.warning("Discarding response from invalid proxy: %s", proxy)
                return

        product_links = response.xpath(
            "/html/body/div[1]/div[2]/div/div/div/div/a/@href"
        ).getall()

        for link in product_links:
            full_url = urljoin(response.url, link)
            yield scrapy.Request(
                url=full_url,
                callback=self.parse_product,
                meta={"retailer": self._extract_retailer(response.url)},
            )

        next_page = response.xpath(
            "/html/body/div[1]/div[2]/div/nav/ul/li[last()]/a/@href"
        ).get()

        if next_page:
            yield scrapy.Request(
                url=urljoin(response.url, next_page),
                callback=self.parse,
            )

    def parse_product(self, response):
        loader = ProductItemLoader(response=response)

        xpath_map = loader.default_item_class.__class__.__mro__[0]
        field_xpaths = ProductItemLoader.FIELD_XPATH_MAP

        for field_name, xpath_expr in field_xpaths.items():
            loader.add_xpath(field_name, xpath_expr)

        loader.add_value("url", response.url)
        loader.add_value("retailer", response.meta.get("retailer", "unknown"))

        yield loader.load_item()

    @staticmethod
    def _extract_retailer(url):
        from urllib.parse import urlparse
        parsed = urlparse(url)
        domain_parts = parsed.netloc.split(".")
        if len(domain_parts) >= 2:
            return domain_parts[-2]
        return parsed.netloc
