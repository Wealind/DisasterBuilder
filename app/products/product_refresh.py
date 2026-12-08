"""国内PCの観測と、ネット接続不要のDB反映を分離する。"""

import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from sqlalchemy import select

from app.products.amazon_scraper import (
    AmazonBlockedError, AmazonSearchError, canonical_product_url, is_product_image_url,
    parse_product_observation,
)


VERSION = 1
STATUSES = {"available", "unavailable", "discontinued", "retryable"}
FIELDS = {"id", "item_id", "price", "image_url", "is_active"}


def _price_ok(value):
    return type(value) is int and 0 < value <= 2_147_483_647


def _state(product):
    return {field: getattr(product, field) for field in FIELDS}


def _desired(before, observation):
    update = before.copy()
    if observation["status"] == "discontinued":
        update["is_active"] = False
    if observation["status"] == "available":
        for field in ("price", "image_url"):
            if observation.get(field) is not None:
                update[field] = observation[field]
    return update


def validate_package(package, digest):
    if (set(package) != {"version", "created_at", "rows", "checksum"}
            or type(package["version"]) is not int or package["version"] != VERSION):
        raise ValueError("更新ファイルの形式が不正です")
    contents = {key: value for key, value in package.items() if key != "checksum"}
    if package["checksum"] != digest(contents):
        raise ValueError("更新ファイルのチェックサムが一致しません")
    created = datetime.fromisoformat(package["created_at"])
    now = datetime.now(timezone.utc)
    if created.tzinfo is None or not now - timedelta(days=7) <= created <= now + timedelta(minutes=5):
        raise ValueError("更新ファイルの作成時刻が有効範囲外です")
    rows = package["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("更新対象がありません")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"asin", "before", "observation", "observed_at"}:
            raise ValueError("商品更新行の形式が不正です")
        observed = datetime.fromisoformat(row["observed_at"])
        if observed.tzinfo is None or not created - timedelta(days=2) <= observed <= created:
            raise ValueError("商品の観測時刻が有効範囲外です")
        asin, before, observation = row["asin"], row["before"], row["observation"]
        if not isinstance(asin, str) or not re.fullmatch(r"[A-Z0-9]{10}", asin) or asin in seen:
            raise ValueError("ASINが不正または重複しています")
        seen.add(asin)
        if (not isinstance(before, dict) or set(before) != FIELDS or before["is_active"] is not True
                or any(type(before[field]) is not int or before[field] <= 0 for field in ("id", "item_id"))
                or (before["price"] is not None and not _price_ok(before["price"]))
                or (before["image_url"] is not None and not isinstance(before["image_url"], str))):
            raise ValueError("更新前の商品情報が不正です")
        if not isinstance(observation, dict) or observation.get("status") not in STATUSES:
            raise ValueError("観測結果が不正です")
        status = observation["status"]
        expected = {"status", "price", "image_url"} if status == "available" else (
            {"status", "reason"} if status == "retryable" else {"status"}
        )
        if set(observation) != expected:
            raise ValueError("観測結果の項目が不正です")
        if status == "retryable" and (
            not isinstance(observation["reason"], str) or not re.fullmatch(r"[a-z_0-9]{1,60}", observation["reason"])
        ):
            raise ValueError("再確認理由が不正です")
        if status == "available":
            price, image = observation["price"], observation["image_url"]
            if (price is not None and not _price_ok(price)) or (image is not None and not is_product_image_url(image)):
                raise ValueError("取得した価格または画像URLが不正です")
    if all(row["observation"]["status"] == "retryable" for row in rows):
        raise ValueError("確認できた商品ページがありません")
    return rows


def apply_package(session_factory, rows, *, check_only=False):
    """全商品の前提を照合してから更新する。検証・適用ともAmazonに接続しない。"""
    from app.models import Product

    by_asin = {row["asin"]: row for row in rows}
    with session_factory.begin() as session:
        products = session.scalars(
            select(Product).where(Product.asin.in_(by_asin)).order_by(Product.id).with_for_update()
        ).all()
        if len(products) != len(rows):
            raise ValueError("更新ファイルのASINがDBに揃っていません")
        changes = []
        already_applied = 0
        for product in products:
            row = by_asin[product.asin]
            current = _state(product)
            before, desired = row["before"], _desired(row["before"], row["observation"])
            if current != before and current != desired:
                raise ValueError(f"更新前の情報がDBと一致しません ({product.asin})")
            if current != desired:
                changes.append((product, desired))
            elif current != before:
                already_applied += 1
        if changes and already_applied:
            raise ValueError("更新前と更新済みの商品が混在しています")
        if not check_only:
            for product, desired in changes:
                product.price = desired["price"]
                product.image_url = desired["image_url"]
                product.is_active = desired["is_active"]
            session.flush()
        return len(changes)


def collect_package(session_factory, digest, log, interval, *, asins=()):
    from playwright.sync_api import Error, sync_playwright
    from app.models import Product

    query = select(Product).where(Product.asin.is_not(None), Product.is_active.is_(True))
    if asins:
        query = query.where(Product.asin.in_(asins))
    with session_factory() as session:
        rows = [{"asin": product.asin, "before": _state(product)} for product in session.scalars(
            query.order_by(Product.id)
        )]
    if not rows or (asins and {row["asin"] for row in rows} != set(asins)):
        raise ValueError("更新対象がありません")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            for index, row in enumerate(rows):
                if index:
                    time.sleep(interval)
                asin = row["asin"]
                try:
                    response = page.goto(canonical_product_url(asin), wait_until="domcontentloaded", timeout=30000)
                    if response is None:
                        raise AmazonSearchError("レスポンスなし")
                    observation = parse_product_observation(
                        page.content() if response.status < 400 else "", asin, status=response.status, url=page.url
                    )
                except AmazonBlockedError:
                    log("blocked", asin=asin)
                    raise
                except (Error, AmazonSearchError, ValueError):
                    observation = {"status": "retryable", "reason": "page_fetch_failed"}
                row["observed_at"] = datetime.now(timezone.utc).isoformat()
                row["observation"] = observation
                log("observation", asin=asin, **observation)
        finally:
            browser.close()
    package = {"version": VERSION, "created_at": datetime.now(timezone.utc).isoformat(), "rows": rows}
    package["checksum"] = digest(package)
    validate_package(package, digest)
    return package


def notify(summary):
    webhook = os.getenv("PRODUCT_REFRESH_ALERT_WEBHOOK", "").strip()
    if not webhook:
        return "unconfigured"
    try:
        url = urlsplit(webhook)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            return "invalid_url"
        # text はそのままメッセージ型Webhookにも渡せるようにする。
        data = {**summary, "text": "Disaster Builder 商品更新 " + summary["status"]}
        request = Request(webhook, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                          {"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=10) as response:
            return "sent" if 200 <= response.status < 300 else "failed"
    except (OSError, ValueError):
        return "failed"


def publish_package(path):
    target = os.getenv("PRODUCT_REFRESH_SSH_TARGET", "").strip()
    root = os.getenv("PRODUCT_REFRESH_REMOTE_ROOT", "").strip()
    if not re.fullmatch(r"(?:[A-Za-z0-9_][\w.-]*@)?[A-Za-z0-9][A-Za-z0-9.-]*", target, re.ASCII):
        raise ValueError("商品更新用のSSH接続先を設定してください")
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", root) or ".." in PurePosixPath(root).parts:
        raise ValueError("本番のアプリディレクトリを絶対パスで設定してください")
    inbox = PurePosixPath(root) / "data/amazon/archive/incoming"
    remote_file = inbox / f"refresh-{uuid4().hex}.json"
    options = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=20",
               "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3"]
    ssh = ["ssh", *options, target]
    port = os.getenv("PRODUCT_REFRESH_IAP_PORT", "").strip()
    if port:
        if target != "mybuildia-server" or root != "/opt/mybuildia/disaster-builder/current":
            raise ValueError("IAP更新の接続先が本番構成と一致しません")
        if not port.isascii() or not port.isdecimal() or not 1024 <= int(port) <= 65535:
            raise ValueError("IAPのローカルポートが不正です")
        with path.open("rb") as stream:
            subprocess.run(
                ["ssh", *options, "-p", port, target, "sudo -n /usr/local/sbin/disaster-product-refresh"],
                stdin=stream, check=True,
            )
        return
    subprocess.run([*ssh, f"mkdir -p -- {inbox}"], check=True)
    subprocess.run(["scp", *options, str(path.resolve()), f"{target}:{remote_file}"], check=True)
    cli = "venv/bin/python -m app.import_amazon_products"
    subprocess.run([*ssh, (
        f"cd -- {root} && {cli} --refresh-check {remote_file} && {cli} --refresh-apply {remote_file}"
    )], check=True)


def prepare_catalog(rows, products_path, selection_path, read_json):
    catalog, selection = read_json(products_path), read_json(selection_path)
    products = {row["asin"]: row for row in catalog["products"]}
    if len(products) != len(catalog["products"]):
        raise ValueError("商品正本に重複ASINがあります")
    for row in rows:
        if row["asin"] not in products:
            raise ValueError(f"商品正本にASINがありません ({row['asin']})")
        product = products[row["asin"]]
        status, observed_at = row["observation"]["status"], row["observed_at"]
        previous = product.get("refresh_observed_at")
        if previous and datetime.fromisoformat(previous) > datetime.fromisoformat(observed_at):
            raise ValueError(f"商品正本により新しい更新があります ({row['asin']})")
        price_at = product.get("price_observed_at")
        if (row["observation"].get("price") is not None and price_at
                and datetime.fromisoformat(price_at) > datetime.fromisoformat(observed_at)):
            raise ValueError(f"商品正本により新しい価格があります ({row['asin']})")
        product.update(refresh_observed_at=observed_at, last_refresh_status=status)
        if status == "retryable":
            continue
        product["availability"] = status
        if status == "available":
            price, image = row["observation"]["price"], row["observation"]["image_url"]
            product["latest_price_status"] = "observed" if price is not None else "missing"
            if price is not None:
                product.update(price=price, price_observed_at=observed_at)
            if image is not None:
                product["image_url"] = image
    return catalog, selection


def run_refresh(mode, path, *, log_path, digest, read_json, save_json, interval, asins=()):
    run_id = uuid4().hex

    def log(event, **details):
        entry = {"at": datetime.now(timezone.utc).isoformat(), "run_id": run_id, "mode": mode, "event": event, **details}
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, ensure_ascii=False) + "\n")

    committed = False
    phase = "start"
    try:
        if log_path.resolve() == path.resolve():
            raise ValueError("更新ファイルとログには別のパスを指定してください")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log("started")
        from app.database import SessionLocal

        if mode == "collect":
            if path.exists():
                raise ValueError("新しい更新ファイル名を指定してください")
            package = collect_package(SessionLocal, digest, log, interval, asins=asins)
            save_json(path, package)
            rows = package["rows"]
            changes = sum(row["before"] != _desired(row["before"], row["observation"]) for row in rows)
        elif mode == "publish":
            from app.import_amazon_products import PRODUCTS_PATH, SELECTION_PATH, load_products, products_id

            package = read_json(path)
            rows = validate_package(package, digest)
            apply_package(SessionLocal, rows, check_only=True)
            catalog, selection = prepare_catalog(rows, PRODUCTS_PATH, SELECTION_PATH, read_json)
            phase = "publish"
            with TemporaryDirectory(prefix="disaster-product-refresh-") as directory:
                transfer = Path(directory) / "refresh.json"
                save_json(transfer, package)
                publish_package(transfer)
            committed = True
            phase = "local_sync"
            changes = apply_package(SessionLocal, rows)
            save_json(PRODUCTS_PATH, catalog)
            selection["products_id"] = products_id(load_products([PRODUCTS_PATH]))
            save_json(SELECTION_PATH, selection)
        else:
            rows = validate_package(read_json(path), digest)
            changes = apply_package(SessionLocal, rows, check_only=mode == "check")
            committed = mode == "apply"
        phase = "finish"
        counts = Counter(row["observation"]["status"] for row in rows)
        incomplete = sum(
            row["observation"]["status"] == "available"
            and (row["observation"]["price"] is None or row["observation"]["image_url"] is None)
            for row in rows
        )
        summary = {"status": "warning" if counts["retryable"] or incomplete else "ok", "mode": mode, "run_id": run_id,
                   "changes": changes, "observations": dict(counts), "incomplete": incomplete}
        if summary["status"] == "warning" and mode == "collect":
            summary["notification"] = notify(summary)
        log("finished", **{key: value for key, value in summary.items() if key not in {"mode", "run_id"}})
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    except (Exception, KeyboardInterrupt) as error:
        status = "failed"
        if committed:
            status = "log_failed_after_apply" if phase == "finish" else "local_sync_failed_after_publish"
        summary = {"status": status, "mode": mode, "run_id": run_id, "phase": phase, "error": type(error).__name__}
        summary["notification"] = notify(summary)
        try:
            if log_path.resolve() != path.resolve():
                log("failed", **{key: value for key, value in summary.items() if key not in {"mode", "run_id"}})
        except OSError:
            pass
        print(json.dumps(summary, ensure_ascii=False), file=sys.stderr)
        if isinstance(error, (ValueError, AmazonSearchError)):
            print(str(error), file=sys.stderr)
        return 1
