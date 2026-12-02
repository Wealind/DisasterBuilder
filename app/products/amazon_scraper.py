import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup


AMAZON = "https://www.amazon.co.jp"
RESULTS = '[data-component-type="s-search-result"][data-asin]'
BLOCKED = {401, 403, 407, 429, 503}


class AmazonSearchError(Exception):
    pass


class AmazonBlockedError(AmazonSearchError):
    pass


@dataclass(frozen=True)
class AmazonProduct:
    asin: str
    name: str
    price: int | None
    image_url: str | None
    product_url: str
    brand: str | None


def canonical_product_url(asin: str, associate_tag: str = "") -> str:
    query = "?" + urlencode({"tag": associate_tag}) if associate_tag else ""
    return f"{AMAZON}/dp/{asin}{query}"


def _price(text: str) -> int | None:
    text = unicodedata.normalize("NFKC", text).strip()
    digits = r"(\d+|\d{1,3}(?:,\d{3})+)"
    match = re.fullmatch(rf"(?:¥\s*{digits}|{digits}\s*円)", text)
    if match:
        return int((match[1] or match[2]).replace(",", "")) or None
    return None


def check_access(html, status, url):
    if status in BLOCKED:
        raise AmazonBlockedError(f"アクセス制限を検知しました (HTTP {status})")
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True).lower() if soup.title else ""
    if (
        soup.select_one('#captchacharacters, form[action*="validateCaptcha"], img[src*="/captcha/"]')
        or "/validatecaptcha" in url.lower()
        or re.search(r"robot check|access denied|request blocked|service unavailable|アクセスが拒否", title)
        or "ご迷惑をおかけしています" in soup.get_text(" ", strip=True)
        or "cs_503" in html
    ):
        raise AmazonBlockedError("CAPTCHA またはアクセス制限ページを検知しました")
    if urlsplit(url).hostname != "www.amazon.co.jp":
        raise AmazonSearchError("想定外のホストへ移動しました")
    return soup


def parse_search_results(
    html: str, *, associate_tag: str = "", status: int = 200, url: str = AMAZON
) -> list[AmazonProduct]:
    soup = check_access(html, status, url)
    if status >= 400:
        raise AmazonSearchError(f"検索ページの取得に失敗しました (HTTP {status})")
    cards = soup.select(RESULTS) or soup.select(".s-main-slot .s-result-item[data-asin]")
    if not cards and not soup.select_one(".s-main-slot, .s-no-outline[role=heading], .s-no-results"):
        raise AmazonSearchError("検索結果欄を確認できません")

    products = []
    for card in cards[:30]:
        asin = card["data-asin"].strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{10}", asin):
            continue
        heading = card.select_one("h2")
        price = card.select_one(".a-price:not(.a-text-price) .a-offscreen")
        image = card.select_one("img.s-image[src]")
        brand = card.select_one('[data-cy="brand-recipe"], [data-brand]')
        brand_name = (brand.get("data-brand") or brand.get_text(" ", strip=True)) if brand else None
        products.append(AmazonProduct(
            asin=asin,
            name=heading.get_text(" ", strip=True) if heading else "",
            price=_price(price.get_text(" ", strip=True)) if price else None,
            image_url=image["src"] if image else None,
            product_url=canonical_product_url(asin, associate_tag),
            brand=brand_name or None,
        ))
    return products


def is_product_image_url(url):
    if not isinstance(url, str) or not url or len(url) > 2000:
        return False
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.netloc in {"m.media-amazon.com", "images-na.ssl-images-amazon.com",
                                                         "images-fe.ssl-images-amazon.com"}
            and parts.path.startswith("/images/I/"))


def parse_product_observation(html, asin, *, status, url):
    soup = check_access(html, status, url)
    if status != 200:
        return {"status": "retryable", "reason": f"http_{status}"}
    identity = soup.select_one("#ASIN, input[name='ASIN']")
    canonical = soup.select_one("link[rel='canonical']")
    observed = identity.get("value") if identity else (
        urlsplit(canonical.get("href", "")).path.rstrip("/").split("/")[-1] if canonical else None
    )
    path_asin = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:/|$)", urlsplit(url).path)
    if not path_asin or path_asin[1] != asin or observed != asin or not soup.select_one("#productTitle"):
        return {"status": "retryable", "reason": "asin_unconfirmed"}
    availability = soup.select_one("#availability, #outOfStock")
    message = availability.get_text(" ", strip=True) if availability else ""
    cart = soup.select_one("#add-to-cart-button:not([disabled]), #buy-now-button:not([disabled])")
    if not cart and re.fullmatch(r"(?:この商品は)?販売(?:を|は)(?:終了しました|終了しております)[。.]?", message):
        return {"status": "discontinued"}
    if not cart and re.search(r"現在在庫切れ|現在お取り扱いできません|一時的に在庫切れ|入荷時期は未定", message):
        return {"status": "unavailable"}
    if not cart:
        return {"status": "retryable", "reason": "offer_unconfirmed"}
    price_node = soup.select_one("#corePrice_feature_div .a-price:not(.a-text-price) .a-offscreen, "
                                 "#corePriceDisplay_desktop_feature_div .priceToPay .a-offscreen")
    image_node = soup.select_one("#landingImage")
    image = next((value for key in ("data-old-hires", "src")
                  if is_product_image_url(value := image_node.get(key))), None) if image_node else None
    return {"status": "available", "price": _price(price_node.get_text()) if price_node else None, "image_url": image}


def scrape_amazon(keyword: str, *, associate_tag: str = "") -> list[AmazonProduct]:
    from playwright.sync_api import Error, sync_playwright

    url = f"{AMAZON}/s?{urlencode({'k': keyword})}"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if response is None:
                    raise AmazonSearchError("検索ページのレスポンスを取得できません")
                html = page.content() if response.status < 400 else ""
                return parse_search_results(
                    html, associate_tag=associate_tag, status=response.status, url=page.url
                )
            finally:
                browser.close()
    except Error as exc:
        network_error = re.search(r"\bnet::(ERR_[A-Z0-9_]+)\b", str(exc))
        if network_error:
            raise AmazonSearchError(f"検索ページの通信に失敗しました ({network_error[1]})") from exc
        raise AmazonSearchError("Chromium の起動または検索ページの取得に失敗しました") from exc
