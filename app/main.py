import math
import os
import re

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from pydantic import BaseModel, Field, field_validator, model_validator

from app.database import Base, engine, check_database_connection
from app.calculator import calculate_supplies
from app.stock_master import (
    BY_NAME, FAMILY_CATEGORIES, MASTER, management_status,
    scope_rule, source_details,
)
from app import models


# ========================================
# ディレクトリ設定
# ========================================

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "").strip().rstrip("/") or "https://disaster.mybuildia.com"
GA4_MEASUREMENT_ID = os.getenv("GA4_MEASUREMENT_ID", "").strip()
GA4_EVENTS = (
    "amazon_affiliate_click",
    "household_configured",
    "stock_registered",
    "backpack_created",
    "backpack_item_registered",
    "item_detail_viewed",
    "product_selection_viewed",
    "purchase_list_added",
    "purchase_received",
    "stock_updated",
    "stock_consumed",
    "stock_discarded",
    "expiry_filtered",
)

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


# ========================================
# 起動・終了処理
# ========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    yield


# ========================================
# FastAPI
# ========================================

app = FastAPI(
    title="Disaster Builder",
    description="家庭向け防災用品構成・備蓄管理サービス",
    version="0.7.0",
    lifespan=lifespan,
)


# ========================================
# 静的ファイル
# ========================================

app.mount(
    "/static",
    StaticFiles(
        directory=str(BASE_DIR / "static")
    ),
    name="static",
)


# ========================================
# リクエストモデル
# ========================================

class CalculateRequest(BaseModel):

    managed_items: dict[str, list[str]] = Field(default_factory=dict)
    stock_settings: dict = Field(default_factory=dict)
    stock_details: dict = Field(default_factory=dict)

    registered_backpacks: int | None = Field(default=None, ge=0)

    # 家族構成

    adults: int = Field(
        ge=0,
        le=30
    )

    children: int = Field(
        ge=0,
        le=30
    )

    infants: int = Field(
        default=0,
        ge=0,
        le=30
    )

    seniors: int = Field(
        default=0,
        ge=0,
        le=30
    )

    pets: int = Field(
        default=0,
        ge=0,
        le=30
    )

    # 備蓄日数

    days: int = Field(
        ge=1,
        le=30
    )

    go_days: int = Field(
        default=1,
        ge=1,
        le=3
    )

    # 非常持ち出し条件

    backpack_capacity: float = Field(
        default=30,
        ge=0,
        allow_inf_nan=False
    )

    max_carry_weight: float = Field(
        default=10,
        ge=0,
        allow_inf_nan=False
    )

    # 表示区分

    storage_type: str = Field(
        default="all",
        pattern=r"^(all|home|go)$"
    )

    # 並び順

    sort_by: str = Field(
        default="category",
        pattern=r"^(category|priority)$"
    )

    # 自宅備蓄の所有数量

    owned: dict[str, float] = Field(
        default_factory=dict
    )

    # 非常持ち出しの所有数量

    owned_go: dict[str, float] = Field(
        default_factory=dict
    )

    # 選択済み商品

    selected_products: dict[str, int] = Field(
        default_factory=dict
    )


    # ========================================
    # 所有数量のバリデーション
    # ========================================

    @field_validator("owned", "owned_go")
    @classmethod
    def validate_owned(cls, values):

        for item_id, quantity in values.items():

            if not math.isfinite(quantity):

                raise ValueError(
                    f"Invalid quantity: {item_id}"
                )

            if quantity < 0:

                raise ValueError(
                    f"Quantity must be non-negative: {item_id}"
                )

        return values


    # ========================================
    # 家族構成のバリデーション
    # ========================================

    @model_validator(mode="after")
    def validate_family(self):

        if self.adults + self.children < 1:

            raise ValueError(
                "家族の人数は1人以上にしてください。"
            )

        if self.infants > self.children:

            raise ValueError(
                "乳幼児の人数は子供の人数以下にしてください。"
            )

        if self.seniors > self.adults:

            raise ValueError(
                "高齢者の人数は大人の人数以下にしてください。"
            )

        return self


# ========================================
# 共通ページ表示
# ========================================

PAGE_SEO = {
    "stock": {
        "path": "/",
        "title": "防災用品チェックリスト・備蓄管理ツール",
        "description": "家族構成や備蓄日数に合わせて必要な防災用品と数量を自動計算。飲料水・非常食・携帯トイレなどの在庫、不足数、保存期限を管理できる無料の防災備蓄管理ツールです。",
        "sitemap": True,
    },
    "backpack": {
        "path": "/backpack",
        "title": "非常持ち出し袋・防災リュックの中身チェックリスト",
        "description": "家族構成に合わせて非常持ち出し袋に必要な用品と数量を自動計算。防災リュックごとの中身、不足数、重量、容量をまとめて管理できます。",
        "sitemap": True,
    },
    "expiry": {
        "path": "/expiry",
        "title": "非常食・防災備蓄品の賞味期限・使用期限管理",
        "description": "非常食や保存水、防災用品の期限をタイムラインで管理。期限切れや期限が近い備蓄品を確認し、買い替えやローリングストックに役立てられます。",
        "sitemap": True,
    },
    "criteria": {
        "path": "/criteria",
        "title": "防災備蓄の必要量は？ 家族人数・備蓄日数別の計算基準",
        "description": "1〜5人家族の3日・7日・14日分の防災備蓄量を比較。飲料水・非常食・携帯トイレなど全73品目の必要数量と算出根拠を、公的機関の資料を参考に解説します。",
        "sitemap": True,
    },
    "shopping": {
        "path": "/shopping",
        "title": "購入リスト",
        "description": "不足している防災用品や購入予定の商品を確認できます。",
        "noindex": True,
    },
    "privacy": {
        "path": "/privacy",
        "title": "プライバシーポリシー",
        "description": "Disaster Builderで入力した家族構成や備蓄情報の保存先、数量計算時の送信、外部サービスへの接続について説明します。",
    },
    "terms": {
        "path": "/terms",
        "title": "利用規約・免責事項",
        "description": "Disaster Builderの利用条件、防災用品の算出結果の使い方、外部ショップの商品情報に関する免責事項を説明します。",
    },
}

SITE_HOME = f"{PUBLIC_SITE_URL}/"
HOME_STRUCTURED_DATA = {
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": "WebSite",
            "@id": f"{SITE_HOME}#website",
            "url": SITE_HOME,
            "name": "Disaster Builder",
            "inLanguage": "ja",
        },
        {
            "@type": "WebApplication",
            "@id": f"{SITE_HOME}#application",
            "url": SITE_HOME,
            "name": "Disaster Builder",
            "description": PAGE_SEO["stock"]["description"],
            "applicationCategory": "UtilitiesApplication",
            "operatingSystem": "Web browser",
            "inLanguage": "ja",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": 0, "priceCurrency": "JPY"},
            "isPartOf": {"@id": f"{SITE_HOME}#website"},
        },
    ],
}


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap():
    root = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for page in PAGE_SEO.values():
        if page.get("sitemap"):
            entry = ElementTree.SubElement(root, "url")
            ElementTree.SubElement(entry, "loc").text = PUBLIC_SITE_URL + page["path"]
    return Response(ElementTree.tostring(root, encoding="utf-8", xml_declaration=True), media_type="application/xml")


@app.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots():
    return f"User-agent: *\nAllow: /\nSitemap: {PUBLIC_SITE_URL}/sitemap.xml\n"


def analytics_enabled(request: Request):
    return (
        request.url.scheme == "https"
        and str(request.base_url).rstrip("/") == PUBLIC_SITE_URL
        and bool(re.fullmatch(r"G-[A-Z0-9]+", GA4_MEASUREMENT_ID))
    )


@app.get("/_analytics/{page}", include_in_schema=False)
def analytics_frame(request: Request, page: str):
    seo = PAGE_SEO.get(page)
    if not seo or not analytics_enabled(request):
        return Response(status_code=404)
    return templates.TemplateResponse(
        request=request,
        name="analytics_frame.html",
        context={
            "measurement_id": GA4_MEASUREMENT_ID,
            "analytics_events": GA4_EVENTS,
            "page_location": PUBLIC_SITE_URL + seo["path"],
            "page_title": seo["title"] + "｜Disaster Builder",
        },
        headers={
            "X-Robots-Tag": "noindex, nofollow",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "frame-ancestors 'self'",
        },
    )


def render_page(
    request: Request,
    page: str,
    **context,
):
    seo = PAGE_SEO.get(page)
    return templates.TemplateResponse(
        request=request,
        name=f"{page}.html",
        context={
            "active_page": page,
            "copyright_year": date.today().year,
            "seo": seo,
            "canonical_url": PUBLIC_SITE_URL + seo["path"] if seo else None,
            "og_image_url": f"{PUBLIC_SITE_URL}/static/brand/disaster-builder-og.png",
            "structured_data": HOME_STRUCTURED_DATA if page == "stock" else None,
            "analytics_page": page if seo and analytics_enabled(request) else None,
            "analytics_events": GA4_EVENTS,
            **context,
        },
    )


def criteria_quantity(item, formula, unit):
    if formula == "規格別設定":
        return "電池の規格ごとに、機器の必要本数や手入力の目標から設定"
    if formula == "機器別の予備設定":
        return "補聴器の予備電池を、家庭で区分ごとに設定"

    factors, _, divisor = formula.removeprefix("暑熱条件のみ").removeprefix("切上(").removesuffix(")").partition("÷")
    terms = factors.split("×")
    prefix = next((label for key, label in (
        ("P", "1人"), ("U", "利用者1人"), ("A", "ペット1頭"), ("B", "リュック1個につき"),
    ) if key in terms), "1世帯")
    if "U" in terms and item.category == "ペット用品":
        prefix = "利用するペット1頭"
    amount = next((term for term in terms if term.isdecimal()), "1")
    if "D" in terms:
        period = "1週間" if divisor == "7" else "1日"
        prefix += period
    suffix = "（日数分に換算し、端数は切り上げ）" if divisor else ""
    if item.name == "冷却用品":
        suffix = "（暑熱条件を設定した場合）"
    elif item.name == "使い捨てカイロ":
        suffix = "（冬季のみ）"
    return f"{prefix}{amount}{unit}{suffix}"


@app.get("/criteria", response_class=HTMLResponse)
def criteria(request: Request):
    priority_labels = {"必": "必須", "推": "推奨", "任": "任意"}
    rules = {"home": {}, "go": {}}
    household = dict.fromkeys(FAMILY_CATEGORIES.values(), 1)
    for scope, categories in rules.items():
        for item in MASTER:
            rule = getattr(item, scope)
            if rule == "—":
                continue
            _, state, priority, unit = scope_rule(item, scope, 1, 1, 1, 1, {})
            status = management_status(item, scope, None, {}, household, {}, state, priority, False)
            sources = source_details(item)
            basis = "Disaster Builderの独自基準"
            if item.name == "携帯トイレ":
                basis = "公的機関の目安（東京都）" if scope == "home" else "公的機関の在宅用の目安を採用（東京都）"
            elif item.name == "飲料水" and scope == "home":
                basis = "公的機関の目安（農林水産省）"
            elif item.name == "主食":
                basis = "独自基準（1日3回の食事を想定）"
            elif sources and item.name != "飲料水":
                basis = "独自基準（品目や備え方は公的資料を参照）"
            categories.setdefault(item.category, []).append({
                "name": item.name,
                "quantity": criteria_quantity(item, rule[2:], unit),
                "priority": priority_labels[rule[0]],
                "basis": basis,
                "sources": sources if item.name != "飲料水" or scope == "home" else [],
                "addable": status["addable"],
            })

    examples = {}
    for days in (3, 7, 14):
        examples[days] = []
        for name in ("飲料水", "主食", "おかず・スープ", "携帯トイレ"):
            item = BY_NAME[name]
            amounts = []
            for people in range(1, 6):
                quantity, _, _, unit = scope_rule(item, "home", people, days, 0, 0, {})
                amounts.append(f"{quantity}{unit}")
            examples[days].append({"name": name, "amounts": amounts})
    return render_page(request, "criteria", rules=rules, examples=examples)


@app.get("/privacy", response_class=HTMLResponse)
def privacy(request: Request):
    return render_page(request, "privacy")


@app.get("/terms", response_class=HTMLResponse)
def terms(request: Request):
    return render_page(request, "terms")


# 問い合わせ窓口の公開までルート登録を保留する。
def contact(request: Request):
    return render_page(request, "contact", contact_email=os.getenv("CONTACT_EMAIL", "").strip())


# ========================================
# 防災用品の構成
# ========================================

@app.get("/builder", include_in_schema=False)
def builder(request: Request):
    params = {key: value for key, value in request.query_params.items()
              if key in {"item", "storage", "category", "missing", "sort"}}
    return RedirectResponse(f"/shopping?{urlencode({**params, 'view': 'all'})}")


# ========================================
# 自宅備蓄管理
# ========================================

@app.get("/", response_class=HTMLResponse)
@app.get("/stock", response_class=HTMLResponse, include_in_schema=False)
def stock(request: Request):

    return render_page(
        request,
        "stock"
    )


# ========================================
# 非常持ち出し管理
# ========================================

@app.get("/backpack", response_class=HTMLResponse)
def backpack(request: Request):

    return render_page(
        request,
        "backpack"
    )


# ========================================
# 期限・点検管理
# ========================================

@app.get("/expiry", response_class=HTMLResponse)
def expiry(request: Request):
    return render_page(request, "expiry")


# ========================================
# 購入リスト
# ========================================

@app.get("/shopping", response_class=HTMLResponse)
def shopping(request: Request):

    return render_page(
        request,
        "shopping"
    )


# ========================================
# 購入・消費履歴
# ========================================

@app.get("/history", include_in_schema=False)
@app.get("/settings", include_in_schema=False)
def former_settings():
    return RedirectResponse("/")


# ========================================
# ヘルスチェック
# ========================================

@app.get("/health")
def health():

    check_database_connection()

    return {
        "status": "ok"
    }


# ========================================
# 防災用品計算API
# ========================================

@app.post("/api/calculate")
def calculate(data: CalculateRequest):

    return calculate_supplies(
        **data.model_dump()
    )
