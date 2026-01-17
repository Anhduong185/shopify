# Site selectors configuration

DEFAULTS = {
    'title': ['h1', '.product-title', '.product_title', '[itemprop="name"]'],
    'price': ['.price', '[itemprop="price"]', '.product-price', '.money'],
    'description': ['#description', '.product-description', '.desc', '[itemprop="description"]'],
    'images': ['.product-image', '.gallery-image', 'img[data-src]', 'img']
}

# Specific domain overrides can go here
SITE_CONFIGS = {
    # 'example.com': { 'title': '.custom-title-class' ... }
}
