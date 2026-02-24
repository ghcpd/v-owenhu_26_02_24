# Alpha-Retail-Spider

A distributed web crawling framework built on Scrapy and Scrapy-Redis for large-scale retail product monitoring and price intelligence.

## Architecture

- **Scrapy-Redis** scheduler for distributed URL management across multiple crawler nodes
- **Local-first duplicate filter** to reduce Redis round-trips before global deduplication
- **Three-stage item pipeline**: data cleaning → MySQL persistence → Redis caching
- **Proxy rotation** with runtime validation via internal proxy pool
- **Token-based authentication** with automatic refresh on expiry
- **Comprehensive error logging** middleware for debugging anti-bot and auth failures

## Project Structure

```
alpha_retail_spider/
├── scrapy.cfg
├── README.md
└── alpha_retail_spider/
    ├── __init__.py
    ├── items.py
    ├── middlewares.py
    ├── pipelines.py
    ├── settings.py
    └── spiders/
        ├── __init__.py
        └── alpha_retail.py
```

## Quick Start

```bash
pip install scrapy scrapy-redis pymysql redis requests
scrapy crawl alpha_retail
```

## Configuration

Key settings in `settings.py`:

| Setting | Description |
|---------|-------------|
| `REDIS_URL` | Redis connection for distributed scheduling |
| `MYSQL_HOST` / `MYSQL_DATABASE` | MySQL target for item persistence |
| `PROXY_POOL_URL` | Internal proxy gateway endpoint |
| `AUTH_TOKEN_ENDPOINT` | Token refresh service URL |

## Dependencies

- Python 3.10+
- Scrapy 2.11+
- Scrapy-Redis 0.7+
- PyMySQL
- Redis
- Requests
