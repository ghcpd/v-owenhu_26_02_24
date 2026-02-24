import scrapy
from scrapy.loader import ItemLoader
from scrapy.loader.processors import TakeFirst, MapCompose, Join


def strip_whitespace(value):
    return value.strip() if isinstance(value, str) else value


def parse_price(value):
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0
    return value


def normalize_availability(value):
    if isinstance(value, str):
        lowered = value.lower().strip()
        if "in stock" in lowered:
            return "in_stock"
        elif "out of stock" in lowered or "sold out" in lowered:
            return "out_of_stock"
        elif "pre-order" in lowered or "preorder" in lowered:
            return "pre_order"
    return "unknown"


class ProductItem(scrapy.Item):
    product_id = scrapy.Field()
    name = scrapy.Field()
    brand = scrapy.Field()
    price = scrapy.Field()
    original_price = scrapy.Field()
    currency = scrapy.Field()
    availability = scrapy.Field()
    category = scrapy.Field()
    description = scrapy.Field()
    image_url = scrapy.Field()
    rating = scrapy.Field()
    review_count = scrapy.Field()
    sku = scrapy.Field()
    url = scrapy.Field()
    retailer = scrapy.Field()
    crawl_timestamp = scrapy.Field()


class ProductItemLoader(ItemLoader):
    default_item_class = ProductItem
    default_output_processor = TakeFirst()

    name_in = MapCompose(strip_whitespace)

    price_in = MapCompose(strip_whitespace, parse_price)
    original_price_in = MapCompose(strip_whitespace, parse_price)

    availability_in = MapCompose(strip_whitespace, normalize_availability)

    description_in = MapCompose(strip_whitespace)
    description_out = Join(" ")

    FIELD_XPATH_MAP = {
        "name": "/html/body/div[1]/div[2]/div/div[1]/div[2]/h1/text()",
        "brand": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[1]/a/span/text()",
        "price": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[3]/div/span[1]/text()",
        "original_price": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[3]/div/span[2]/text()",
        "currency": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[3]/div/span[1]/@data-currency",
        "availability": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[4]/span/text()",
        "category": "/html/body/div[1]/div[1]/nav/ol/li[last()]/a/text()",
        "description": "/html/body/div[1]/div[2]/div/div[2]/div[1]/div/p/text()",
        "image_url": "/html/body/div[1]/div[2]/div/div[1]/div[1]/div/img/@src",
        "rating": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[5]/div/span[1]/text()",
        "review_count": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[5]/div/span[2]/text()",
        "sku": "/html/body/div[1]/div[2]/div/div[1]/div[2]/div[6]/span[2]/text()",
        "product_id": "/html/body/div[1]/div[2]/div/div[1]/div[2]/@data-product-id",
    }
