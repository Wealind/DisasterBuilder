"use strict";

// ========================================
// 備蓄管理データ
// ========================================

const STOCK_KEY = "disaster_builder_inventory_v1";

let stockData = loadObject(STOCK_KEY);

if (!Array.isArray(stockData.lots)) {
    stockData.lots = [];
}

if (!Array.isArray(stockData.history)) {
    stockData.history = [];
}

if (!Array.isArray(stockData.managedIds)) {
    stockData.managedIds = [];
}

let stockItems = [];
let stockCatalog = [];
let stockSupplemental = [];
let stockEditState = null;


// ========================================
// 共通処理
// ========================================

function stockToday() {

    const date = new Date();

    return [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0")
    ].join("-");
}


function stockFutureDate(days) {

    const date = new Date();

    date.setDate(date.getDate() + days);

    return [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0")
    ].join("-");
}


function stockNewId() {

    return globalThis.crypto?.randomUUID?.()
        || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}


function stockClone(data) {

    return JSON.parse(JSON.stringify(data));
}


function stockQuantity(value) {

    return Math.round(Number(value) * 1000000)
        / 1000000;
}


function stockGetLots(itemId) {

    return stockData.lots.filter(
        lot => String(lot.itemId) === String(itemId)
    );
}


function stockIsManaged(itemId) {

    return stockData.managedIds.some(
        id => String(id) === String(itemId)
    );
}


// ========================================
// 期限判定
// ========================================

function stockLotStatus(lot) {

    if (lot.expiryMode === "legacy") {
        return "legacy";
    }

    if (lot.expiryMode === "none") {
        return "valid";
    }

    if (
        lot.expiryMode !== "date" ||
        !lot.expiry
    ) {
        return "unknown";
    }

    if (lot.expiry < stockToday()) {
        return "expired";
    }

    if (lot.expiry <= stockFutureDate(30)) {
        return "soon";
    }

    return "valid";
}


// ========================================
// 備蓄数量の計算
//
// 期限未確認の商品も暫定的に含める。
// 期限切れの商品だけを除外する。
// ========================================

function stockValidQuantity(itemId) {

    return stockQuantity(

        stockGetLots(itemId)
            .filter(lot => {

                const status = stockLotStatus(lot);

                return (
                    status === "valid" ||
                    status === "soon" ||
                    status === "legacy" ||
                    status === "unknown"
                );
            })
            .reduce(
                (total, lot) =>
                    total + Number(lot.quantity),
                0
            )
    );
}


function stockPhysicalQuantity(itemId) {

    return stockQuantity(

        stockGetLots(itemId).reduce(
            (total, lot) =>
                total + Number(lot.quantity),
            0
        )
    );
}


function stockShortage(item) {
    if (item.basis && ["乾電池", "救急セット"].includes(item.name)) return item.home_shortage;

    return Math.max(
        0,
        stockQuantity(
            item.home_required -
            stockValidQuantity(item.id)
        )
    );
}


// ========================================
// ステータス別数量
// ========================================

function stockStatusQuantity(itemId, status) {

    return stockQuantity(

        stockGetLots(itemId)

            .filter(
                lot => stockLotStatus(lot) === status
            )

            .reduce(
                (total, lot) =>
                    total + Number(lot.quantity),
                0
            )
    );
}


// ========================================
// 保存処理
// ========================================

function stockSave(nextData) {

    saveObject(STOCK_KEY, nextData);

    stockData = nextData;

    stockSyncOwned();
}


function stockSyncOwned() {

    stockData.managedIds.forEach(itemId => {

        ownedHome[itemId] =
            stockValidQuantity(itemId);
    });
}


// ========================================
// 既存の所有数量を移行
// ========================================

function stockMigrate(items) {

    const next = stockClone(stockData);

    let changed = false;

    items.forEach(item => {

        const itemId = String(item.id);

        if (stockIsManaged(itemId)) {
            return;
        }

        const quantity = Number(
            ownedHome[itemId] || 0
        );

        next.managedIds.push(itemId);

        changed = true;

        if (quantity <= 0) {
            return;
        }

        next.lots.push({

            id: stockNewId(),

            itemId,

            name: `${item.name}（簡易登録）`,

            quantity,

            purchased: "",

            expiry: "",

            expiryMode: "legacy",

            location: "",

            createdAt: new Date().toISOString()
        });
    });

    if (changed) {
        stockSave(next);
    }
}


// ========================================
// ボタン生成
// ========================================

function stockButton(label, callback) {

    const button = createElement(
        "button",
        "stock-small-button",
        label
    );

    button.type = "button";

    button.addEventListener(
        "click",
        callback
    );

    return button;
}


// ========================================
// プログレスバー生成
// ========================================

function stockCreateProgress(value, required) {

    const progress = createElement(
        "div",
        "stock-progress"
    );

    const fill = createElement(
        "div",
        "stock-progress-fill"
    );

    const rate = required > 0

        ? Math.min(
            100,
            Math.max(0, value / required * 100)
        )

        : 100;

    fill.style.width = `${rate}%`;

    progress.appendChild(fill);

    progress.setAttribute(
        "role",
        "progressbar"
    );

    progress.setAttribute(
        "aria-valuemin",
        "0"
    );

    progress.setAttribute(
        "aria-valuemax",
        "100"
    );

    progress.setAttribute(
        "aria-valuenow",
        String(Math.round(rate))
    );

    return progress;
}


// ========================================
// フィルター判定
// ========================================

function stockMatchesFilter(item, filter) {
    if (["essential", "recommended", "optional"].includes(filter)) return item.home_priority === filter;

    if (filter === "all") {
        return true;
    }

    if (filter === "short" || filter.startsWith("short-")) {
        return stockShortage(item) > 0 && (filter === "short" || filter === `short-${item.home_priority || item.priority}`);
    }

    return stockGetLots(item.id).some(lot => {

        const status = stockLotStatus(lot);

        if (filter === "unknown") {

            return (
                status === "unknown" ||
                status === "legacy"
            );
        }

        if (filter === "expiry") {

            return status !== "valid";
        }

        return status === filter;
    });
}


// ========================================
// 上部集計
// ========================================

function stockRenderMetrics() {

    for (const priority of ["essential", "recommended"]) {
        const required = stockItems.filter(item => item.basis
            ? item.home_state === "active" && item.home_priority === priority
            : (item.priority || "recommended") === priority);
        const completed = required.filter(item => stockShortage(item) <= 0).length;
        const total = required.length;
        const rate = total ? completed / total * 100 : 0;
        const prefix = `stock-${priority}`;
        setText(`${prefix}-completed`, String(completed));
        setText(`${prefix}-required`, `/ ${total}種類`);
        setText(`${prefix}-shortage`, `残り${total - completed}種類`);
        const progress = byId(`${prefix}-progress`);
        progress.setAttribute("aria-valuenow", String(Math.round(rate)));
        progress.firstElementChild.style.width = `${rate}%`;
    }

    const lots = stockItems.flatMap(
        item => stockGetLots(item.id)
    );

    const expired = lots.filter(
        lot => stockLotStatus(lot) === "expired"
    ).length;

    const soon = lots.filter(
        lot => stockLotStatus(lot) === "soon"
    ).length;

    const unknown = lots.filter(lot => {

        const status = stockLotStatus(lot);

        return (
            status === "unknown" ||
            status === "legacy"
        );

    }).length;

    setText(
        "stock-expired",
        String(expired)
    );

    setText(
        "stock-expiring",
        String(soon)
    );

    setText(
        "stock-unknown",
        String(unknown)
    );

    stockUpdateMetricSelection();
}


// ========================================
// 上部集計の選択状態
// ========================================

function stockUpdateMetricSelection() {

    const filter =
        byId("stock-filter").value;

    document.querySelectorAll(
        "[data-stock-filter]"
    ).forEach(button => {

        const active =
            button.dataset.stockFilter === filter;

        button.classList.toggle(
            "is-active",
            active
        );

        button.setAttribute(
            "aria-pressed",
            String(active)
        );
    });
}


// ========================================
// 上部集計からの絞り込み
// ========================================

function stockSelectMetric(filter) {

    const select = byId("stock-filter");

    select.value =

        select.value === filter

            ? "all"

            : filter;

    // 集計は全カテゴリが対象なので
    // カテゴリの絞り込みを解除する

    byId("stock-category").value = "all";

    stockRender();
}


// ========================================
// 登録済み商品行
// ========================================

function stockCreateLotRow(item, lot) {

    const row = createElement(
        "div",
        "stock-lot"
    );

    const info = createElement(
        "div",
        "stock-lot-info"
    );

    const status = stockLotStatus(lot);

    const details = createElement(
        "div",
        "stock-lot-details"
    );

    details.appendChild(

        createElement(
            "span",
            "",
            `購入日：${lot.purchased || "未登録"}`
        )
    );

    let expiryText = "";
    let expiryClass = "";

    switch (status) {

        case "expired":

            expiryText =
                `期限：${lot.expiry}（期限切れ）`;

            expiryClass = "stock-danger";

            break;

        case "soon":

            expiryText =
                `期限：${lot.expiry}（期限間近）`;

            expiryClass = "stock-shortage";

            break;

        case "unknown":

            expiryText = "期限未確認";

            expiryClass = "stock-warning";

            break;

        case "legacy":

            expiryText = "詳細未確認";

            expiryClass = "stock-warning";

            break;

        default:

            expiryText =

                lot.expiryMode === "none"

                    ? "期限管理対象外"

                    : `期限：${lot.expiry}`;
    }

    details.appendChild(

        createElement(
            "span",
            expiryClass,
            expiryText
        )
    );

    if (lot.location) {

        details.appendChild(

            createElement(
                "span",
                "",
                `保管場所：${lot.location}`
            )
        );
    }

    info.append(

        createElement(
            "div",
            "stock-lot-name",
            lot.name
        ),

        details
    );


    // ====================================
    // 右側：数量・操作ボタン
    // ====================================

    const right = createElement(
        "div",
        "stock-lot-right"
    );

    const quantity = createElement(
        "div",
        "stock-lot-quantity",
        `${format(lot.quantity)}${item.unit}`
    );

    const actions = createElement(
        "div",
        "stock-lot-actions"
    );

    actions.append(

        stockButton(
            "消費・廃棄",
            () => stockOpenDialog(
                "consume",
                item.id,
                lot.id
            )
        ),

        stockButton("削除", () => stockOpenDialog("delete", item.id, lot.id)),
        stockButton(
            "編集",
            () => stockOpenDialog(
                "edit",
                item.id,
                lot.id
            )
        )
    );

    right.append(
        quantity,
        actions
    );

    row.append(
        info,
        right
    );

    return row;
}


// ========================================
// 注意書き生成
// ========================================

function stockCreateNotice(item) {

    const itemId = String(item.id);

    const physical =
        stockPhysicalQuantity(itemId);

    const expired =
        stockStatusQuantity(itemId, "expired");

    const unknown =
        stockStatusQuantity(itemId, "unknown");

    const legacy =
        stockStatusQuantity(itemId, "legacy");

    const parts = [];

    if (expired > 0) {

        parts.push(
            `実所有${format(physical)}${item.unit}`
        );

        parts.push(
            `期限切れ${format(expired)}${item.unit}（集計対象外）`
        );
    }

    if (unknown > 0) {

        parts.push(
            `期限未確認${format(unknown)}${item.unit}（暫定集計）`
        );
    }

    if (legacy > 0) {

        parts.push(
            `簡易登録${format(legacy)}${item.unit}・詳細要確認`
        );
    }

    if (parts.length === 0) {
        return null;
    }

    const notice = createElement(
        "div",
        "stock-notice",
        parts.join("・")
    );

    notice.title =
        "期限切れの商品は備蓄数量から除外しています。" +
        "期限未確認・簡易登録の商品は暫定的に備蓄数量に含めています。" +
        "実際の使用期限を確認してください。";

    return notice;
}


// ========================================
// 備蓄用品カード
// ========================================

function stockCreateCard(item) {
    const owned = stockValidQuantity(item.id);
    const priority = item.basis ? item.home_priority : item.priority;
    const labelStatus = item.home_state === "unset" ? "unset" : priority;
    const priorityLabel = { essential: "必須", recommended: "推奨", optional: "任意", unset: "必要性未確認" }[labelStatus] || "対象外";
    const lots = stockGetLots(item.id);
    const card = createElement("button", "bp-item-card stock-item-card");
    card.type = "button";
    card.id = `stock-card-${item.id}`;
    card.dataset.category = getCategoryDesign(item.category).key;

    card.classList.toggle("has-expired", lots.some(lot => stockLotStatus(lot) === "expired"));
    card.classList.toggle("has-expiring", lots.some(lot => stockLotStatus(lot) === "soon"));
    card.append(
        stockSupplyImage(item, "bp-item-image"),
        createElement("span", "bp-item-name", item.name),
        createElement("span", "bp-item-quantity", `${format(owned)} / ${format(item.home_required)}${item.unit}`),
        stockCreateProgress(owned, item.home_required),
        createElement("span", `stock-item-priority ${labelStatus || ""}`, priorityLabel)
    );
    card.addEventListener("click", () => stockOpenManagement(item));
    return card;
}

function stockSupplyImage(item, className) {
    const visual = dashboardSupplyImage(item, false);
    visual.className = className;
    return visual;
}

function stockOpenManagement(item) {
    openPurchasePlanForItem(item.id, "home", null, "owned");
}

function stockRenderManagement(item, container) {
    const lots = stockGetLots(item.id);
    const supplemental = stockSupplemental.filter(row => row.supplements_item_id === item.id)
        .flatMap(row => stockGetLots(row.id).map(lot => ({ row, lot })));
    const section = createElement("div", "stock-lots");
    const sectionHeading = createElement("div", "stock-lots-heading");
    sectionHeading.append(
        createElement("h3", "", `登録済み用品（${lots.length}件）`),
        stockButton("＋ 追加登録", () => stockOpenDialog("add", item.id))
    );
    section.appendChild(sectionHeading);
    if (!lots.length) section.appendChild(createElement("p", "stock-muted", "備蓄は未登録です。"));
    [...lots].sort((a, b) => (a.expiry || "9999").localeCompare(b.expiry || "9999"))
        .forEach(lot => section.appendChild(stockCreateLotRow(item, lot)));
    if (supplemental.length) {
        section.append(createElement("p", "muted", "絆創膏の既存記録（救急セットの補充品）"));
        for (const { row, lot } of supplemental) {
            section.append(createElement("p", "muted", `${lot.productName || row.name} ${format(lot.quantity)}${row.unit}`));
        }
    }
    const notice = stockCreateNotice(item);
    if (notice) section.appendChild(notice);

    const footer = createElement("div", "bp-management-footer");
    const remove = createRemoveManagedButton(item, "home", refreshItemDetailsPage);
    if (remove) footer.append(remove);
    const rule = item.basis ? createStockRuleDetails(item, "home", lots, async () => {
        await refreshItemDetailsPage();
    }) : null;
    container.replaceChildren(...(rule ? [rule] : []), section, footer);
}

// ========================================
// 画面描画
// ========================================

async function stockRefreshManagement() {
    const result = await fetchCalculation();
    stockCatalog = result.items;
    stockItems = managedStockItems(stockCatalog, "home");
    stockMigrate(stockItems);
    if (byId("stock-items")) stockRender();
}

function stockRender(initialCategory = null) {
    stockRenderMetrics();
    const container = byId("stock-items");
    const categorySelect = byId("stock-category");
    const selectedCategory = typeof initialCategory === "string" ? initialCategory : categorySelect.value;
    const categories = [...new Set(stockItems.map(item => item.category))];
    categorySelect.replaceChildren(new Option("すべてのカテゴリ", "all"),
        ...categories.map(name => new Option(name, name)));
    categorySelect.value = categories.includes(selectedCategory) ? selectedCategory : "all";
    const category = categorySelect.value;
    const filter = byId("stock-filter").value;
    const groups = new Map();

    for (const item of stockItems) {
        if (category !== "all" && item.category !== category) continue;
        if (!groups.has(item.category)) groups.set(item.category, []);
        groups.get(item.category).push(item);
    }

    container.replaceChildren();
    for (const [name, items] of groups) {
        const visible = items.filter(item => stockMatchesFilter(item, filter));
        if (!visible.length) continue;
        container.appendChild(stockCreateCategory(name, visible));
    }

    if (!container.childElementCount) {
        container.appendChild(createElement("div", "stock-empty", "該当する用品はありません。"));
    }
}

function stockCreateCategory(name, visible) {
    const design = getCategoryDesign(name);
    const section = createElement("section", "stock-category-group");
    section.dataset.category = design.key;
    section.style.setProperty("--stock-columns", visible.length);

    const header = createElement("header", "stock-category-heading");
    const title = createElement("h2", "stock-category-name");
    title.append(createDesignIcon(design.icon, "stock-category-icon"), document.createTextNode(name));
    header.appendChild(title);

    const grid = createElement("div", "stock-category-cards");
    grid.append(...visible.map(stockCreateCard));
    section.append(header, grid);
    return section;
}


// ========================================
// ダイアログ
// ========================================

function stockFoodBundles(item) {
    return stockEditState?.mode === "add" && item?.category === "非常食"
        ? item.product_options.filter(product => product.selectable && Object.keys(product.food_components || {}).length > 1)
        : [];
}

function stockUpdateUnit({ preserveBundle = false } = {}) {
    const item = stockCatalog.find(row => String(row.id) === byId("stock-item").value);
    const select = byId("stock-food-bundle");
    const bundles = stockFoodBundles(item);
    if (!preserveBundle) {
        select.replaceChildren(new Option("用品ごとに数量を登録", ""),
            ...bundles.map(product => new Option(product.name, product.id)));
    }
    byId("stock-food-bundle-field").hidden = !bundles.length;
    const product = bundles.find(row => String(row.id) === select.value);
    setText("stock-unit", product ? "（セット）" : item ? `（${item.unit}）` : "");
    setText("stock-food-bundle-summary", product ? Object.values(product.food_components)
        .map(row => `${row.item} ${format(row.quantity)}${row.item === "主食" ? "食" : "食分"}`)
        .join(" ／ ") + "。期限を指定する場合は最も早い期限を入力してください。" : "");
}

function stockUpdateExpiryField() {

    const enabled =

        byId("stock-expiry-mode").value === "date"

        && stockEditState?.mode !== "consume";

    byId("stock-expiry-field").hidden = !enabled;

    byId("stock-expiry").required = enabled;
}


function stockOpenDialog(
    mode,
    itemId = null,
    lotId = null,
    arrival = null
) {

    const form = byId("stock-form");
    if (mode === "add" && itemId !== null) {
        const ids = new Set([String(itemId), ...Object.keys(arrival?.product.food_components || {})]);
        stockMigrate(stockCatalog.filter(item => ids.has(String(item.id))));
    }

    form.reset();

    setText("stock-dialog-error", "");

    stockEditState = {
        mode,
        itemId,
        lotId,
        arrival
    };

    const lot = stockData.lots.find(
        lot => lot.id === lotId
    );

    const deleting = mode === "delete";
    const consuming = mode === "consume" || deleting;

    if (
        (consuming || mode === "edit") &&
        !lot
    ) {

        setText(
            "stock-error",
            "対象の商品が見つかりません。"
        );

        return;
    }

    const select = byId("stock-item");

    select.replaceChildren();

    const candidates = stockItems.some(row => row.id === itemId) || !itemId
        ? stockItems : [...stockItems, ...stockCatalog.filter(row => row.id === itemId)];
    candidates.forEach(item => {

        const option = createElement(
            "option",
            "",
            `${item.category} / ${item.name}`
        );

        option.value = String(item.id);

        select.appendChild(option);
    });

    if (itemId !== null) {

        select.value = String(itemId);
    }

    select.disabled = itemId !== null;

    byId("stock-detail-fields").hidden = consuming;

    byId("stock-date-fields").hidden = consuming;

    byId("stock-reason-field").hidden = !consuming || deleting;

    const quantity = byId("stock-quantity");

    quantity.readOnly = deleting || Boolean(arrival);
    quantity.value = deleting ? lot.quantity : consuming

        ? Math.min(1, Number(lot.quantity))

        : lot?.quantity ?? 1;

    if (consuming) {

        quantity.max = lot.quantity;

    } else {

        quantity.removeAttribute("max");
    }

    byId("stock-name").value =
        arrival?.product.name || lot?.name || "";
    if (arrival) quantity.value = arrival.packages * arrival.product.quantity_per_package;

    byId("stock-purchased").value =
        lot?.purchased || "";

    byId("stock-expiry").value =
        lot?.expiry || "";

    byId("stock-expiry-mode").value =

        lot?.expiryMode === "legacy"

            ? "unknown"

            : lot?.expiryMode || "unknown";

    byId("stock-location").value =
        lot?.location || "";

    setText(

        "stock-dialog-title",

        deleting ? `${lot.name}を削除` : consuming

            ? "消費・廃棄の登録"

            : mode === "edit"

                ? "備蓄情報の編集"

                : "備蓄の追加登録"
    );

    setText(

        "stock-submit",

        deleting ? "削除する" : consuming

            ? "数量を減らす"

            : "登録する"
    );

    stockUpdateUnit();
    byId("stock-food-bundle-field").hidden ||= Boolean(arrival);

    stockUpdateExpiryField();

    byId("stock-dialog").showModal();
}


// ========================================
// 登録・編集・消費・廃棄
// ========================================

async function stockSubmit(event) {

    event.preventDefault();

    setText("stock-dialog-error", "");

    try {

        const state = stockEditState;

        const itemId =
            byId("stock-item").value;

        const item = stockCatalog.find(item => String(item.id) === itemId);

        if (!item || !state) {

            throw new Error(
                "用品を選択してください。"
            );
        }

        const quantity = stockQuantity(
            byId("stock-quantity").value
        );

        if (
            !Number.isFinite(quantity) ||
            quantity <= 0
        ) {

            throw new Error(
                "数量は0より大きくしてください。"
            );
        }

        const next = stockClone(stockData);

        const index = next.lots.findIndex(
            lot => lot.id === state.lotId
        );

        const before = index >= 0

            ? stockClone(next.lots[index])

            : null;

        let after = null;
        let additionalLots = [];

        let action = state.mode;


        // =================================
        // 消費・廃棄
        // =================================

        if (state.mode === "consume" || state.mode === "delete") {

            if (!before) {

                throw new Error(
                    "対象の商品が見つかりません。"
                );
            }

            if (quantity > before.quantity) {

                throw new Error(
                    "所有数量を超えています。"
                );
            }

            action = state.mode === "delete" ? "delete" : byId("stock-reason").value;

            const remaining = state.mode === "delete" ? 0 : stockQuantity(before.quantity - quantity);

            if (remaining <= 0) {

                next.lots.splice(index, 1);

            } else {

                after = {
                    ...before,
                    quantity: remaining
                };

                next.lots[index] = after;
            }


        // =================================
        // 新規登録・編集
        // =================================

        } else {

            const expiryMode =
                byId("stock-expiry-mode").value;

            const expiry =
                byId("stock-expiry").value;

            if (expiryMode === "date" && !expiry) {

                throw new Error(
                    "期限を入力してください。"
                );
            }

            after = {
                ...before,
                id: before?.id || stockNewId(),

                itemId,

                name:

                    byId("stock-name").value.trim()

                    || item.name,

                quantity,

                purchased:
                    byId("stock-purchased").value,

                expiry:
                    expiryMode === "date"
                        ? expiry
                        : "",

                expiryMode,

                location:
                    byId("stock-location").value.trim(),

                createdAt:

                    before?.createdAt

                    || new Date().toISOString(),

                updatedAt:
                    new Date().toISOString()
            };

            if (state.mode === "edit") {

                if (index < 0) {

                    throw new Error(
                        "編集対象が見つかりません。"
                    );
                }

                next.lots[index] = after;

            } else {

                const bundle = stockFoodBundles(item).find(product => String(product.id) === byId("stock-food-bundle").value);
                if (state.arrival) {
                    const received = receivedProductLots(after, state.arrival);
                    after = received.find(lot => lot.itemId === itemId);
                    additionalLots = received.filter(lot => lot.itemId !== itemId);
                } else if (bundle) {
                    if (!Number.isInteger(quantity)) throw new Error("セット数は整数で入力してください。");
                    const groupId = after.id;
                    const lots = Object.entries(bundle.food_components).map(([componentId, component]) => ({
                        ...after,
                        id: componentId === itemId ? groupId : stockNewId(),
                        itemId: componentId,
                        name: bundle.name,
                        quantity: stockQuantity(quantity * component.quantity),
                        bundleId: groupId,
                        productId: bundle.id
                    }));
                    after = lots.find(lot => lot.itemId === itemId);
                    additionalLots = lots.filter(lot => lot.itemId !== itemId);
                }
                next.lots.push(after, ...additionalLots);
            }
        }


        // =================================
        // 履歴を保存
        // =================================

        next.history.push({

            id: stockNewId(),

            itemId,

            action,

            before,

            after,

            quantityChange: stockQuantity(

                (after?.quantity || 0)

                - (before?.quantity || 0)
            ),

            timestamp:
                new Date().toISOString()
        });

        for (const lot of additionalLots) {
            next.history.push({
                id: stockNewId(), itemId: lot.itemId, action, before: null, after: lot,
                quantityChange: lot.quantity, timestamp: lot.updatedAt
            });
        }
        next.managedIds = [...new Set([...next.managedIds, itemId, ...additionalLots.map(lot => lot.itemId)])];

        saveReceivedInventory(state.arrival, () => stockSave(next), [after, ...additionalLots]);
        byId("stock-dialog").close();
        await refreshItemDetailsPage();

    } catch (error) {

        setText(
            "stock-dialog-error",
            error.message
        );
    }
}


// ========================================
// 自宅備蓄管理画面の初期化
// ========================================

async function initStock() {

    try {

        const result = await fetchCalculation();

        stockSupplemental = result.items.filter(item => item.supplemental);
        stockMigrate(stockSupplemental);
        stockCatalog = result.items;
        stockItems = managedStockItems(stockCatalog, "home");

        // 既存の所有数量を初回のみ引き継ぐ

        stockMigrate(stockItems);

        byId("stock-category").addEventListener("change", stockRender);
        byId("stock-filter").addEventListener("change", stockRender);
        // =================================
        // 上部集計クリック
        // =================================

        document.querySelectorAll(
            "[data-stock-filter]"
        ).forEach(button => {

            button.addEventListener(

                "click",

                () => stockSelectMetric(
                    button.dataset.stockFilter
                )
            );
        });


        // =================================
        // 登録ダイアログ
        // =================================

        byId("stock-add-managed-item").addEventListener("click", () =>
            openManagedStockPicker(stockCatalog, "home", null, stockRefreshManagement));

        byId("stock-add").addEventListener(

            "click",

            () => stockOpenDialog("add")
        );

        // =================================
        // URLパラメータ
        // =================================

        const params = new URLSearchParams(
            location.search
        );

        const target = stockItems.find(item => String(item.id) === params.get("item"));
        if (["short", "expired", "soon", "unknown"].includes(params.get("filter"))) {
            byId("stock-filter").value = params.get("filter");
        }
        stockRender(params.get("category"));
        if (target) stockOpenManagement(target);

    } catch (error) {

        setText(
            "stock-error",
            error.message
        );

        byId("stock-items").replaceChildren();
    }
}


// ========================================
// ページ初期化
// ========================================

document.addEventListener(

    "DOMContentLoaded",

    () => {

        stockSyncOwned();
        if (byId("stock-form")) {
            byId("stock-item").addEventListener("change", stockUpdateUnit);
            byId("stock-food-bundle").addEventListener("change", () => stockUpdateUnit({ preserveBundle: true }));
            byId("stock-expiry-mode").addEventListener("change", stockUpdateExpiryField);
            byId("stock-form").addEventListener("submit", stockSubmit);
            byId("stock-cancel").addEventListener("click", () => byId("stock-dialog").close());
        }

        const page = document.querySelector(
            ".main-content"
        )?.dataset.page;

        if (page === "stock") {

            initStock();
        }
    }
);