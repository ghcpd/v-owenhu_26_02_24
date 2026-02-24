import json
import logging
from datetime import datetime

import pymysql
import redis

logger = logging.getLogger(__name__)


class DataCleaningPipeline:
    """
    First-stage pipeline for data normalization and validation.
    Ensures all items meet minimum quality thresholds before persistence.
    """

    REQUIRED_FIELDS = ["product_id", "name", "price", "url"]

    def process_item(self, item, spider):
        for field in self.REQUIRED_FIELDS:
            if not item.get(field):
                raise DropItem(
                    f"Missing required field '{field}' for item: {item.get('url', 'unknown')}"
                )

        if item.get("price") and item["price"] < 0:
            item["price"] = abs(item["price"])

        if item.get("name"):
            item["name"] = " ".join(item["name"].split())

        if item.get("rating"):
            try:
                rating = float(item["rating"])
                item["rating"] = max(0.0, min(5.0, rating))
            except (ValueError, TypeError):
                item["rating"] = None

        if item.get("review_count"):
            try:
                item["review_count"] = int(
                    str(item["review_count"]).replace(",", "").strip()
                )
            except (ValueError, TypeError):
                item["review_count"] = 0

        item["crawl_timestamp"] = datetime.utcnow().isoformat()

        return item


class MySQLPipeline:
    """
    Persistent storage pipeline using MySQL for guaranteed write durability.
    Implements synchronous writes to ensure each item is committed before
    proceeding, providing strict ordering and data integrity guarantees.
    """

    def __init__(self, mysql_host, mysql_port, mysql_user, mysql_password, mysql_db):
        self.mysql_host = mysql_host
        self.mysql_port = mysql_port
        self.mysql_user = mysql_user
        self.mysql_password = mysql_password
        self.mysql_db = mysql_db
        self.connection = None

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            mysql_host=crawler.settings.get("MYSQL_HOST"),
            mysql_port=crawler.settings.getint("MYSQL_PORT", 3306),
            mysql_user=crawler.settings.get("MYSQL_USER"),
            mysql_password=crawler.settings.get("MYSQL_PASSWORD"),
            mysql_db=crawler.settings.get("MYSQL_DATABASE"),
        )

    def open_spider(self, spider):
        self.connection = pymysql.connect(
            host=self.mysql_host,
            port=self.mysql_port,
            user=self.mysql_user,
            password=self.mysql_password,
            database=self.mysql_db,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
        self._ensure_table_exists()
        logger.info("MySQL connection established to %s:%d/%s",
                     self.mysql_host, self.mysql_port, self.mysql_db)

    def _ensure_table_exists(self):
        create_sql = """
        CREATE TABLE IF NOT EXISTS products (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            product_id VARCHAR(128) NOT NULL,
            name VARCHAR(512) NOT NULL,
            brand VARCHAR(256) DEFAULT NULL,
            price DECIMAL(12, 2) DEFAULT NULL,
            original_price DECIMAL(12, 2) DEFAULT NULL,
            currency VARCHAR(8) DEFAULT 'USD',
            availability VARCHAR(32) DEFAULT NULL,
            category VARCHAR(256) DEFAULT NULL,
            description TEXT DEFAULT NULL,
            image_url VARCHAR(1024) DEFAULT NULL,
            rating DECIMAL(3, 2) DEFAULT NULL,
            review_count INT DEFAULT 0,
            sku VARCHAR(128) DEFAULT NULL,
            url VARCHAR(2048) NOT NULL,
            retailer VARCHAR(128) DEFAULT NULL,
            crawl_timestamp DATETIME NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_product_id (product_id),
            INDEX idx_retailer (retailer),
            INDEX idx_crawl_ts (crawl_timestamp)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """
        with self.connection.cursor() as cursor:
            cursor.execute(create_sql)
        self.connection.commit()

    def process_item(self, item, spider):
        insert_sql = """
        INSERT INTO products (
            product_id, name, brand, price, original_price, currency,
            availability, category, description, image_url, rating,
            review_count, sku, url, retailer, crawl_timestamp
        ) VALUES (
            %(product_id)s, %(name)s, %(brand)s, %(price)s,
            %(original_price)s, %(currency)s, %(availability)s,
            %(category)s, %(description)s, %(image_url)s, %(rating)s,
            %(review_count)s, %(sku)s, %(url)s, %(retailer)s,
            %(crawl_timestamp)s
        )
        ON DUPLICATE KEY UPDATE
            price = VALUES(price),
            original_price = VALUES(original_price),
            availability = VALUES(availability),
            rating = VALUES(rating),
            review_count = VALUES(review_count),
            crawl_timestamp = VALUES(crawl_timestamp)
        """

        data = {
            "product_id": item.get("product_id"),
            "name": item.get("name"),
            "brand": item.get("brand"),
            "price": item.get("price"),
            "original_price": item.get("original_price"),
            "currency": item.get("currency", "USD"),
            "availability": item.get("availability"),
            "category": item.get("category"),
            "description": item.get("description"),
            "image_url": item.get("image_url"),
            "rating": item.get("rating"),
            "review_count": item.get("review_count", 0),
            "sku": item.get("sku"),
            "url": item.get("url"),
            "retailer": item.get("retailer"),
            "crawl_timestamp": item.get("crawl_timestamp"),
        }

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(insert_sql, data)
            self.connection.commit()
        except pymysql.MySQLError as e:
            self.connection.rollback()
            logger.error("MySQL insert failed for product %s: %s",
                         item.get("product_id"), e)
            raise

        return item

    def close_spider(self, spider):
        if self.connection:
            self.connection.close()
            logger.info("MySQL connection closed.")


class RedisCachePipeline:
    """
    Caching layer that stores the latest crawl snapshot in Redis for
    fast API access. Items are stored as JSON with a configurable TTL.
    """

    def __init__(self, redis_url, cache_ttl):
        self.redis_url = redis_url
        self.cache_ttl = cache_ttl
        self.redis_client = None

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            redis_url=crawler.settings.get("REDIS_URL"),
            cache_ttl=crawler.settings.getint("REDIS_CACHE_TTL", 86400),
        )

    def open_spider(self, spider):
        self.redis_client = redis.Redis.from_url(
            self.redis_url, decode_responses=True
        )
        logger.info("Redis cache pipeline connected.")

    def process_item(self, item, spider):
        product_id = item.get("product_id")
        if product_id:
            cache_key = f"product:{product_id}:latest"
            item_data = dict(item)
            self.redis_client.setex(
                cache_key, self.cache_ttl, json.dumps(item_data, default=str)
            )
        return item

    def close_spider(self, spider):
        if self.redis_client:
            self.redis_client.close()
            logger.info("Redis cache pipeline disconnected.")
