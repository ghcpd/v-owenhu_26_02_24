BOT_NAME = "alpha_retail_spider"

SPIDER_MODULES = ["alpha_retail_spider.spiders"]
NEWSPIDER_MODULE = "alpha_retail_spider.spiders"

ROBOTSTXT_OBEY = False

CONCURRENT_REQUESTS = 64
CONCURRENT_REQUESTS_PER_DOMAIN = 16

DOWNLOAD_DELAY = 0.25
DOWNLOAD_TIMEOUT = 30

SCHEDULER = "scrapy_redis.scheduler.Scheduler"
DUPEFILTER_CLASS = "alpha_retail_spider.middlewares.LocalFirstDuplicateFilter"

SCHEDULER_PERSIST = True
SCHEDULER_QUEUE_CLASS = "scrapy_redis.queue.PriorityQueue"

REDIS_URL = "redis://redis-cluster.internal:6379/0"

DOWNLOADER_MIDDLEWARES = {
    "alpha_retail_spider.middlewares.ProxyRotationMiddleware": 350,
    "alpha_retail_spider.middlewares.CustomLoggingMiddleware": 999,
}

ITEM_PIPELINES = {
    "alpha_retail_spider.pipelines.DataCleaningPipeline": 100,
    "alpha_retail_spider.pipelines.MySQLPipeline": 300,
    "alpha_retail_spider.pipelines.RedisCachePipeline": 800,
}

MYSQL_HOST = "db-master.internal"
MYSQL_PORT = 3306
MYSQL_USER = "spider_writer"
MYSQL_PASSWORD = "s3cur3_wr1t3r_pa55"
MYSQL_DATABASE = "retail_products"

REDIS_CACHE_TTL = 86400

LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"

RETRY_TIMES = 5
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 8.0

HTTPCACHE_ENABLED = False

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
}

PROXY_POOL_URL = "http://proxy-gateway.internal/api/v1/proxy"
AUTH_TOKEN_ENDPOINT = "http://auth-service.internal/api/v1/token/refresh"
