"use strict";


// ========================================
// LocalStorage
// ========================================

const SETTINGS_KEY = "disaster_builder_settings_v1";
const HOME_KEY = "disaster_builder_owned_v1";
const GO_KEY = "disaster_builder_owned_go_v1";
const BP_STORAGE_KEY = "disaster_builder_backpacks_v1";
const PRODUCT_KEY = "disaster_builder_products_v1";

const COMMON_ITEM_IMAGES = {
    "飲料水": "water.webp",
    "給水袋・ポリタンク": "water_container.webp",
    "主食": "emergency_food.webp",
    "おかず・スープ": "emergency_sides.webp",
    "栄養補助・お菓子": "emergency_snacks.webp",
    "携帯トイレ": "portable_toilet.webp",
    "口腔ケア用品": "oral_care.webp",
    "身体拭きシート": "body_wipes.webp",
    "トイレットペーパー": "toilet_paper.webp",
    "ウェットティッシュ": "wet_tissue.webp",
    "手指消毒用品": "hand_sanitizer.webp",
    "マスク": "mask.webp",
    "生理用品": "sanitary_products.webp",
    "ポリ袋・ゴミ袋": "trash_bags.webp",
    "使い捨て手袋": "disposable_gloves.webp",
    "ティッシュペーパー": "tissues.webp",
    "懐中電灯": "flashlight.webp",
    "LEDランタン": "lantern.webp",
    "ヘッドライト": "headlamp.webp",
    "モバイルバッテリー": "mobile_battery.webp",
    "乾電池": "dry_battery.webp",
    "充電ケーブル": "charging_cable.webp",
    "ポータブル電源": "portable_power_station.webp",
    "毛布": "blanket.webp",
    "アルミブランケット": "emergency_blanket.webp",
    "目隠しポンチョ": "privacy_poncho.webp",
    "使い捨てカイロ": "hand_warmer.webp",
    "タオル": "towel.webp",
    "着替え・下着": "change_of_clothes.webp",
    "冷却用品": "cooling_supplies.webp",
    "防災リュック": "backpack.webp",
    "ホイッスル": "whistle.webp",
    "防災ヘルメット": "helmet.webp",
    "レインコート": "raincoat.webp",
    "作業用手袋・軍手": "gloves.webp",
    "布製ガムテープ": "cloth_duct_tape.webp",
    "マルチツール": "multi_tool.webp",
    "履き物": "footwear.webp",
    "救急セット": "first_aid.webp",
    "常備薬・処方薬": "medicine.webp",
    "体温計": "thermometer.webp",
    "お薬手帳": "medication_notebook.webp",
    "予備の眼鏡・コンタクトレンズ": "spare_eyewear.webp",
    "携帯ラジオ": "radio.webp",
    "緊急連絡先メモ": "contact_note.webp",
    "現金": "cash.webp",
    "筆記用具": "stationery.webp",
    "身分証明書等のコピー": "identity_copies.webp",
    "カセットコンロ": "cassette_stove.webp",
    "カセットガス": "cassette_gas.webp",
    "紙皿": "paper_plates.webp",
    "紙コップ": "paper_cups.webp",
    "割り箸・使い捨てスプーン": "disposable_cutlery.webp",
    "ラップ": "food_wrap.webp",
    "耐熱調理用ポリ袋": "heat_resistant_bags.webp",
    "粉ミルク・液体ミルク": "baby_milk.webp",
    "紙おむつ": "diapers.webp",
    "おしり拭き": "baby_wipes.webp",
    "哺乳瓶": "baby_bottle.webp",
    "離乳食": "baby_food.webp",
    "抱っこひも": "baby_carrier.webp",
    "介護用品": "care_products.webp",
    "大人用紙おむつ": "adult_diapers.webp",
    "介護食": "care_food.webp",
    "入れ歯・洗浄用品": "denture_supplies.webp",
    "補聴器用電池": "hearing_aid_batteries.webp",
    "吸水パッド": "absorbent_pads.webp",
    "ペットフード": "pet_food.webp",
    "ペット用飲料水": "water.webp",
    "ペット用トイレ": "pet_toilet.webp",
    "ペットキャリー": "pet_carrier.webp",
    "リード・ハーネス": "pet_leash.webp",
    "ペット用常備薬": "pet_medicine.webp",
    "非常食": "emergency_food.webp",
    "軍手": "gloves.webp",
    "現金・小銭": "cash.webp",
    "乳児用ミルク": "baby_milk.webp",
    "おしりふき": "baby_wipes.webp",
    "哺乳瓶・授乳用品": "baby_bottle.webp",
    "大人用おむつ": "adult_diapers.webp",
    "ペット用トイレ用品": "pet_toilet.webp",
    "ペット用キャリー": "pet_carrier.webp"
};

const DEFAULT_SETTINGS = {
    adults: 2,
    children: 1,
    pets: 0,
    infants: 0,
    seniors: 0,
    days: 7,
    go_days: 1,
    backpack_capacity: 30,
    max_carry_weight: 10
};

function loadObject(key) {

    try {

        const data = JSON.parse(
            localStorage.getItem(key) || "{}"
        );

        if (
            data &&
            typeof data === "object" &&
            !Array.isArray(data)
        ) {
            return data;
        }

    } catch (error) {

        console.warn(error);
    }

    return {};
}

function saveObject(key, data) {

    localStorage.setItem(
        key,
        JSON.stringify(data)
    );
}

function loadSettings() {

    const saved = loadObject(SETTINGS_KEY);

    const settings = {
        ...DEFAULT_SETTINGS
    };

    Object.keys(settings).forEach(key => {

        const value = saved[key] ?? saved[
            key.replaceAll("_", "-")
        ];

        if (
            value !== undefined &&
            value !== null &&
            value !== "" &&
            Number.isFinite(Number(value))
        ) {
            settings[key] = Number(value);
        }
    });

    return settings;
}

function loadOwned(key) {

    const result = {};

    Object.entries(loadObject(key))
        .forEach(([id, value]) => {

            const quantity = Number(value);

            if (
                Number.isFinite(quantity) &&
                quantity >= 0
            ) {
                result[id] = quantity;
            }
        });

    return result;
}

function loadSelectedProducts() {

    const result = {};

    Object.entries(loadObject(PRODUCT_KEY))
        .forEach(([id, value]) => {

            const productId = Number(value);

            if (
                Number.isInteger(productId) &&
                productId > 0
            ) {
                result[id] = productId;
            }
        });

    return result;
}

let settings = loadSettings();
let ownedHome = loadOwned(HOME_KEY);
let selectedProducts = loadSelectedProducts();



// ========================================
// 共通処理
// ========================================

function byId(id) {

    return document.getElementById(id);
}

function setText(id, value) {

    const element = byId(id);

    if (element) {
        element.textContent = value;
    }
}

function createElement(tag, className, text) {

    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (text !== undefined) {
        element.textContent = text;
    }

    return element;
}

function format(value) {

    return Number(value).toLocaleString(
        "ja-JP",
        {
            maximumFractionDigits: 2
        }
    );
}

function yen(value) {

    if (
        value === null ||
        value === undefined
    ) {
        return "価格未登録";
    }

    return "¥" + format(value);
}

function safeUrl(value) {

    if (!value) return null;

    try {

        const url = new URL(value);

        if (
            url.protocol === "https:" ||
            url.protocol === "http:"
        ) {
            return url.href;
        }

    } catch {
        return null;
    }

    return null;
}

function showError(message) {

    setText("page-error", message);
}

function setProgress(id, value) {

    const element = byId(id);

    if (!element) return;

    element.style.width =
        `${Math.max(0, Math.min(100, value))}%`;

    element.style.background =
        value > 100
            ? "var(--danger)"
            : "var(--primary)";
}


// ========================================
// SVGアイコン
// ========================================

const iconPaths = {

    dashboard:
        "M3 3H10V10H3Z M14 3H21V10H14Z " +
        "M3 14H10V21H3Z M14 14H21V21H14Z",

    builder:
        "M4 6H20 M4 12H20 M4 18H20 " +
        "M8 3V9 M16 9V15 M10 15V21",

    home:
        "M3 10L12 3L21 10V21H3Z " +
        "M9 21V13H15V21",

    bag:
        "M8 5V3H16V5 M5 9Q5 5 12 5 " +
        "Q19 5 19 9V21H5Z M8 13H16V18H8Z",

    calendar:
        "M3 5H21V21H3Z M7 2V8 M17 2V8 " +
        "M3 10H21 M12 13V16L15 18",

    cart:
        "M2 3H5L8 15H19L22 6H6 " +
        "M9 20H9.1 M18 20H18.1",

    history:
        "M3 12A9 9 0 1 0 6 5 " +
        "M3 3V9H9 M12 7V12L16 15",

    settings:
        "M12 8A4 4 0 1 0 12 16 " +
        "A4 4 0 1 0 12 8 " +
        "M12 2V5 M12 19V22 M2 12H5 " +
        "M19 12H22 M5 5L7 7 M17 17L19 19 " +
        "M19 5L17 7 M7 17L5 19",

    box:
        "M3 6L12 2L21 6V18L12 22L3 18Z " +
        "M3 6L12 10L21 6 M12 10V22",

    check:
        "M3 3H21V21H3Z M7 12L10 15L17 8"
};

function createSvg(path, strokeWidth = 1.5) {

    const namespace =
        "http://www.w3.org/2000/svg";

    const svg = document.createElementNS(
        namespace,
        "svg"
    );

    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", strokeWidth);
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");

    const pathElement =
        document.createElementNS(namespace, "path");

    pathElement.setAttribute("d", path);

    svg.appendChild(pathElement);

    return svg;
}

function renderIcons() {

    document.querySelectorAll("[data-icon]")
        .forEach(element => {

            const path =
                iconPaths[element.dataset.icon];

            if (!path) return;

            element.replaceChildren(
                createSvg(path, 1.6)
            );
        });
}


// ========================================
// 防災用品アイコン
// ========================================

function loadBackpackInventory() {
    const raw = localStorage.getItem(BP_STORAGE_KEY);
    if (raw === null) {
        return { bags: null, consumedExisting: {} };
    }
    const data = JSON.parse(raw);
    if (Array.isArray(data)) {
        return { bags: data, consumedExisting: {} };
    }
    if (!Array.isArray(data?.bags)) {
        throw new Error("リュック保存データが不正です。");
    }
    return { bags: data.bags, consumedExisting: data.consumedExisting ?? {} };
}

function isBackpackItem(item) {
    return item.name === "防災リュック";
}

function carryInventoryDate(offset = 0) {
    const date = new Date();
    date.setDate(date.getDate() + offset);
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
}

function isCarryLotExpired(lot, today) {
    return lot.expiryMode === "date" && Boolean(lot.expiry) && lot.expiry < today;
}

function roundCarryQuantity(quantity) {
    return Math.round(quantity * 1000000) / 1000000;
}

function summarizeCarryLots(bags) {
    const items = new Map();
    const today = carryInventoryDate();
    for (const bag of bags) {
        if (bag.isPreview) continue;
        for (const lot of bag.lots || []) {
            const quantity = Number(lot.quantity);
            if (!Number.isFinite(quantity) || quantity <= 0) continue;

            const id = String(lot.itemId);
            const item = items.get(id) ?? { assignedExisting: 0, valid: 0 };
            if (lot.source === "existing-go") {
                item.assignedExisting += quantity;
            }
            if (!isCarryLotExpired(lot, today)) {
                item.valid += quantity;
            }
            items.set(id, item);
        }
    }
    return items;
}

function carryOwnership(inventory) {
    const bags = inventory.bags ?? [];
    const legacy = loadOwned(GO_KEY);
    const lotsByItem = summarizeCarryLots(bags);
    const owned = { ...legacy };
    for (const id of new Set([...lotsByItem.keys(), ...Object.keys(inventory.consumedExisting)])) {
        const lots = lotsByItem.get(id);
        const deduction = (lots?.assignedExisting ?? 0) + (inventory.consumedExisting[id] ?? 0);
        const unassigned = Math.max(0, roundCarryQuantity((legacy[id] ?? 0) - deduction));
        owned[id] = roundCarryQuantity(unassigned + (lots?.valid ?? 0));
    }
    return { owned, registeredBackpacks: bags.filter(bag => !bag.isPreview).length };
}

const MANAGED_ITEMS_KEY = "disaster_builder_managed_items_v1";
const STOCK_SETTINGS_KEY = "disaster_builder_stock_settings_v1";
const STOCK_LOT_DETAILS_KEY = "disaster_builder_stock_lot_details_v1";
const FIRST_AID_PARTS = ["絆創膏", "ガーゼ", "包帯", "医療用テープ", "傷用消毒用品", "はさみ", "ピンセット"];

function detailedOwnership(home, bags) {
    const records = loadObject(STOCK_LOT_DETAILS_KEY);
    const result = {};
    const today = new Date().toLocaleDateString("sv-SE");
    for (const [scope, lots] of [["home", home], ["go", (bags ?? []).filter(bag => !bag.isPreview).flatMap(bag => bag.lots || [])]]) {
        for (const lot of lots) {
            result[lot.itemId] ??= {};
            const row = result[lot.itemId][scope] ??= { has_stock: true, portable: 0, verified: 0, specs: {} };
            if (isCarryLotExpired(lot, today)) continue;
            const record = records[lot.id] || {};
            const quantity = Number(lot.quantity) || 0;
            if (record.portable && (record.verified || String(lot.itemId) !== "22")) row.portable += quantity;
            if (record.verified) row.verified += quantity;
            if (lot.unit === "携帯パック") row.unit = (row.unit || 0) + quantity;
            if (record.spec) row.specs[record.spec] = (row.specs[record.spec] || 0) + quantity;
        }
    }
    return result;
}

function managedStockItems(items, scope) {
    return items.filter(item => !item.supplemental && (item.management?.[scope]?.visible ??
        Boolean(item[`${scope}_required`] || item[`${scope}_owned`])))
        .map(item => ({ ...item, unit: item[`${scope}_unit`] || item.unit }));
}

function setManagedStockItem(scope, item, enabled) {
    const settings = loadObject(MANAGED_ITEMS_KEY);
    const ids = new Set(settings[scope] || []);
    if (enabled) ids.add(String(item.id));
    else ids.delete(String(item.id));
    settings[scope] = [...ids];
    saveObject(MANAGED_ITEMS_KEY, settings);
}

function createRemoveManagedButton(item, scope, refresh) {
    const status = item.management?.[scope];
    if (!status?.removable) return null;
    const button = createElement("button", "button button-outline", "管理対象から外す");
    button.type = "button";
    button.addEventListener("click", async () => {
        if (!window.confirm(`${item.name}を管理対象から外しますか？ 登録済みの在庫・購入プラン・履歴は保存されます。`)) return;
        setManagedStockItem(scope, item, false);
        await refresh();
    });
    return button;
}

function openManagedStockPicker(items, scope, category, refresh) {
    const candidates = items.filter(item => {
        const status = item.management?.[scope];
        return status && (!category || item.category === category) && (status.addable || status.configurable);
    });
    const dialog = createElement("dialog", "bp-bag-dialog bp-item-management-dialog");
    const content = createElement("div", "bp-management-products");
    const title = createElement("h2", "", category ? `${category}の用品を追加` : "用品を追加");
    const categoryPicker = createElement("select");
    categoryPicker.setAttribute("aria-label", "追加する用品のカテゴリ");
    categoryPicker.append(...[...new Set(candidates.map(item => item.category))].map(name => new Option(name, name)));
    const options = createElement("div", "bp-management-products");
    categoryPicker.hidden = Boolean(category);
    function render() {
        options.replaceChildren();
        for (const item of candidates.filter(row => row.category === categoryPicker.value)) {
            const row = createElement("div");
            if (item.management[scope].addable) {
                const button = createElement("button", "button button-outline", `＋ ${item.name}`);
                button.type = "button";
                button.addEventListener("click", async () => {
                    setManagedStockItem(scope, item, true);
                    dialog.close();
                    await refresh();
                });
                row.append(button);
            } else {
                row.append(createElement("strong", "", item.name));
                row.append(createStockRuleDetails(item, scope, [], async () => {
                    dialog.close();
                    await refresh();
                }));
            }
            options.append(row);
        }
        if (!options.childElementCount) options.append(createElement("p", "muted", "追加できる用品はありません。"));
    }
    categoryPicker.addEventListener("change", render);
    const close = createElement("button", "button button-outline", "閉じる");
    close.type = "button";
    close.addEventListener("click", () => dialog.close());
    content.append(title, categoryPicker, options, close);
    dialog.append(content);
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    document.body.append(dialog);
    render();
    dialog.showModal();
}

function preparationItems(items, scope) {
    return items.filter(item => item.basis
        ? item[`${scope}_state`] === "active" && item[`${scope}_priority`] === "essential"
        : !item.recommended_food);
}

function readinessNote(items, scope) {
    const scopes = scope === "all" ? ["home", "go"] : [scope];
    const entries = scopes.flatMap(key => items.map(item => [item, key]));
    const recommended = entries.filter(([item, key]) => item[`${key}_priority`] === "recommended" && item[`${key}_state`] === "active");
    const complete = recommended.filter(([item, key]) => item[`${key}_shortage`] === 0).length;
    const unset = entries.filter(([item, key]) => item[`${key}_state`] === "unset").length;
    return `推奨 ${complete} / ${recommended.length}${unset ? `・必要性未確認 ${unset}件` : ""}`;
}

function createStockRuleDetails(item, scope, lots, refresh) {
    const panel = createElement("details", "bp-management-products");
    panel.append(createElement("summary", "", "必要数量の根拠・個別設定"));
    const state = item[`${scope}_state`];
    const priority = { essential: "必須", recommended: "推奨", optional: "任意" }[item[`${scope}_priority`]];
    const rule = item[`${scope}_rule`];
    panel.append(createElement("p", "muted", [priority, rule,
        state === "unset" ? "必要性・目標未確認" : state === "out" ? "対象外" : "",
        item.basis, "P＝人数、D＝日数、U＝利用人数・消費量、A＝ペット頭数、B＝登録リュック数（未登録時は1）"].filter(Boolean).join(" · ")));
    for (const source of item.sources || []) {
        const link = createElement("a", "", `${source.title}（${source.section}）`);
        link.href = source.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        const paragraph = createElement("p");
        paragraph.append(link);
        panel.append(paragraph);
    }
    const settings = loadObject(STOCK_SETTINGS_KEY);
    const cfg = settings[item.name] ?? {};
    function field(label, value, inputType = "number") {
        const wrapper = createElement("label", "bp-detail-note");
        const input = createElement("input");
        input.type = inputType;
        if (inputType === "number") input.min = "0";
        input.value = value ?? "";
        wrapper.append(document.createTextNode(label + " "), input);
        panel.append(wrapper);
        return input;
    }
    const override = field(`個別目標（${item[`${scope}_unit`] || item.unit}）`, cfg[scope]);
    const users = rule?.includes("U") ? field(item.name === "ペット用トイレ" ? "犬・猫等の1日消費量の合計" : "実際の利用人数・頭数", cfg.users) : null;
    const condition = { "使い捨てカイロ": "winter", "冷却用品": "heat", "カセットコンロ": "cooking", "カセットガス": "cooking" }[item.name];
    const selected = createElement("select");
    selected.append(new Option("初期設定／未確認", ""), new Option("利用する", "true"), new Option("対象外", "false"));
    const enabled = condition ? settings[condition] : cfg.enabled;
    selected.value = enabled === undefined ? "" : String(enabled);
    const label = createElement("label", "bp-detail-note", "利用条件 ");
    label.append(selected);
    panel.append(label);
    let targets;
    let device;
    if (item.name === "乾電池") {
        const rows = item.battery_rows?.[scope] || [];
        for (const row of rows) panel.append(createElement("p", "muted", `${row.spec}　所有 ${row.owned}・必要 ${row.required}・不足 ${row.shortage}`));
        const targetText = Object.entries(cfg.targets?.[scope] || {}).map(([spec, n]) => `${spec}=${n}`).join("、");
        targets = field("予備目標（例 単3形=4、ボタン電池:CR2032=2）", targetText, "text");
        const deviceText = (cfg.devices || []).filter(entry => entry.scope === scope).map(entry =>
            [entry.name, entry.power, entry.spec, entry.count, entry.cells, entry.reserves].join(",")).join("；");
        device = field("機器（機器名,batteryまたはusb,規格,台数,使用本数,交換回数。複数は；区切り）", deviceText, "text");
    }
    const details = loadObject(STOCK_LOT_DETAILS_KEY);
    const changes = [];
    for (const lot of lots) {
        const record = details[lot.id] ?? {};
        const fields = createElement("fieldset");
        fields.append(createElement("legend", "", lot.productName || lot.name || item.name));
        if (item.name === "乾電池") {
            const input = createElement("input");
            input.value = record.spec || item.product_options.find(product => String(product.id) === String(lot.productId))?.battery_spec || "";
            input.placeholder = "規格未確認";
            const label = createElement("label", "", "電池規格 ");
            label.append(input);
            fields.append(label);
            changes.push(() => { record.spec = input.value.trim(); });
        }
        if (item.name === "救急セット") {
            const check = document.createElement("input");
            check.type = "checkbox";
            check.checked = Boolean(record.commercial);
            const label = createElement("label", "", "内容確認済みの市販セット ");
            label.append(check);
            fields.append(label);
            const parts = FIRST_AID_PARTS.map(part => {
                const input = createElement("input");
                input.type = "checkbox";
                input.checked = record.parts?.includes(part) || false;
                const label = createElement("label", "", part + " ");
                label.append(input);
                fields.append(label);
                return [part, input];
            });
            changes.push(() => {
                record.commercial = check.checked;
                record.parts = parts.filter(([, input]) => input.checked).map(([part]) => part);
                record.verified = check.checked || record.parts.filter(part => part !== "絆創膏").length >= 2;
            });
        }
        if (scope === "home" && item.shareable) {
            const check = createElement("input");
            check.type = "checkbox";
            check.checked = Boolean(record.portable);
            const label = createElement("label", "", item.name.includes("眼鏡") ? "このロットは眼鏡で、保管場所から持ち出せる " : "保管場所から持ち出せる（兼用） ");
            label.append(check);
            fields.append(label);
            changes.push(() => { record.portable = check.checked; });
        }
        if (fields.children.length > 1) {
            panel.append(fields);
            changes.push(() => { details[lot.id] = record; });
        }
    }
    const save = createElement("button", "button", "個別設定を保存");
    save.type = "button";
    save.addEventListener("click", async () => {
        const next = { ...cfg };
        if (override.value === "") delete next[scope];
        else if (override.validity.valid) next[scope] = Number(override.value);
        else { override.reportValidity(); return; }
        if (users) {
            if (users.value === "") delete next.users;
            else if (users.validity.valid) next.users = Number(users.value);
            else { users.reportValidity(); return; }
        }
        const value = selected.value ? selected.value === "true" : undefined;
        if (condition) settings[condition] = value;
        else next.enabled = value;
        if (targets) {
            next.targets = { ...next.targets, [scope]: Object.fromEntries(targets.value.split(/[、;]/).map(entry => entry.split("=")).filter(([key, count]) => key && count).map(([key, count]) => [key.trim(), Number(count)])) };
            const devices = device.value.split(/[；;]/).filter(Boolean).map(line => {
                const [name, power, spec, count, cells, reserves = 1] = line.split(",").map(part => part.trim());
                return { name, power, spec, count: Number(count), cells: Number(cells), reserves: Number(reserves), scope };
            });
            next.devices = [...(next.devices || []).filter(entry => entry.scope !== scope), ...devices];
        }
        changes.forEach(change => change());
        settings[item.name] = next;
        saveObject(STOCK_SETTINGS_KEY, settings);
        saveObject(STOCK_LOT_DETAILS_KEY, details);
        await refresh();
    });
    panel.append(save);
    return panel;
}

async function fetchCalculation(sort = "category") {

    stockSyncOwned();
    const inventory = loadBackpackInventory();
    const carry = carryOwnership(inventory);
    const response = await fetch(
        "/api/calculate",
        {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                ...settings,

                sort_by: sort,

                owned: ownedHome,
                owned_go: carry.owned,
                managed_items: loadObject(MANAGED_ITEMS_KEY),
                stock_settings: loadObject(STOCK_SETTINGS_KEY),
                stock_details: detailedOwnership(stockData.lots, inventory.bags),
                registered_backpacks: carry.registeredBackpacks
            })
        }
    );

    if (!response.ok) {

        throw new Error(
            `計算APIエラー：${response.status}`
        );
    }

    const result = await response.json();
    purchasePlansV3 = loadObject(PURCHASE_PLAN_KEY);
    if (migrateLegacyFood(result)) return fetchCalculation(sort);
    return applyPurchasePlansV3(result);
}


// ========================================
// 家庭情報
// ========================================

function renderHousehold() {

    let family =
        `大人${settings.adults}人・` +
        `子供${settings.children}人`;

    if (settings.infants > 0) family += `（乳幼児${settings.infants}人）`;
    if (settings.seniors > 0) family += `・高齢者${settings.seniors}人`;
    if (settings.pets > 0) family += `・ペット${settings.pets}匹`;

    setText("family-info", family);

    setText(
        "home-days-info",
        `自宅備蓄：${settings.days}日分`
    );

    setText(
        "go-days-info",
        `持ち出し：${settings.go_days}日分`
    );
}


// ========================================
// 金額表示
// ========================================

function renderPrice(prefix, result) {

    const price =
        result.known_total_price ??
        result.total_price;

    setText(
        `${prefix}-price`,
        yen(price)
    );

    const notes = [];

    if (result.remaining_purchase_items > 0) {
        notes.push(`購入予定を含めても不足する用品：${result.remaining_purchase_items}種類`);
    }


    if (result.has_unpriced_items) {
        notes.push("価格未登録の用品を除く");
    }

    if (result.has_sample_products) {
        notes.push("仮価格の商品を含む");
    }

    setText(
        `${prefix}-price-note`,
        notes.join(" ／ ")
    );
}


// ========================================
// 家庭設定画面
// ========================================

function initSettings() {

    const form = byId("settings-form");

    if (!form) return;

    Object.keys(DEFAULT_SETTINGS)
        .forEach(key => {

            const input = byId(key);

            if (input) {
                input.value = settings[key];
            }
        });

    form.addEventListener(
        "submit",
        event => {

            event.preventDefault();

            showError("");

            if (!form.reportValidity()) return;

            const nextSettings = {};

            Object.keys(DEFAULT_SETTINGS)
                .forEach(key => {

                    nextSettings[key] =
                        Number(byId(key).value);
                });

            if (
                nextSettings.adults +
                nextSettings.children < 1
            ) {

                showError(
                    "家族の人数は1人以上にしてください。"
                );

                return;
            }

            if (
                nextSettings.infants >
                nextSettings.children
            ) {

                showError(
                    "乳幼児の人数は子供の人数以下にしてください。"
                );

                return;
            }

            if (
                nextSettings.seniors >
                nextSettings.adults
            ) {

                showError(
                    "高齢者の人数は大人の人数以下にしてください。"
                );

                return;
            }

            try {

                saveObject(
                    SETTINGS_KEY,
                    nextSettings
                );

                settings = nextSettings;

                window.location.href = "/";

            } catch (error) {

                showError(
                    "家庭設定を保存できませんでした。"
                );
            }
        }
    );
}


// ========================================
// ダッシュボード
// ========================================

function renderPreparationRate(items, type) {

    const targets = items.filter(
        item =>
            Number(item[`${type}_required`]) > 0
    );

    const completed = targets.filter(
        item =>
            Number(item[`${type}_shortage`]) === 0
    ).length;

    const rate = targets.length
        ? Math.round(
            completed / targets.length * 100
        )
        : 0;

    setText(
        `${type}-rate`,
        targets.length
            ? `${rate}%`
            : "対象なし"
    );

    setText(
        `${type}-detail`,
        `${completed} / ${targets.length}種類 準備完了`
    );

    setProgress(`${type}-progress`, rate);
}

// ========================================
// モバイルメニュー
// ========================================

function initMobileMenu() {

    const menu = byId("mobile-menu");
    const sidebar = byId("sidebar");
    const overlay = byId("sidebar-overlay");

    if (!menu || !sidebar || !overlay) {
        return;
    }

    function setOpen(open) {

        sidebar.classList.toggle(
            "open",
            open
        );

        overlay.hidden = !open;

        menu.setAttribute(
            "aria-expanded",
            String(open)
        );
    }

    menu.addEventListener(
        "click",
        () => {

            setOpen(
                !sidebar.classList.contains("open")
            );
        }
    );

    overlay.addEventListener(
        "click",
        () => setOpen(false)
    );

    document.addEventListener(
        "keydown",
        event => {

            if (event.key === "Escape") {
                setOpen(false);
            }
        }
    );

    window.matchMedia("(min-width: 769px)")
        .addEventListener(
            "change",
            event => {

                if (event.matches) {
                    setOpen(false);
                }
            }
        );
}


// ========================================
// 初期化
// ========================================

document.addEventListener(
    "DOMContentLoaded",
    () => {

        renderIcons();

        initMobileMenu();

        setText(
            "current-date",
            new Date().toLocaleDateString(
                "ja-JP",
                {
                    year: "numeric",
                    month: "long",
                    day: "numeric"
                }
            )
        );

        const page = document.querySelector(
            ".main-content"
        )?.dataset.page;

        if (byId("bp-lot-form")) initBackpack();
        switch (page) {
            case "history":
                renderFoodHistory();
                break;

            case "dashboard":
                initDashboard();
                break;

            case "settings":
                initSettings();
                break;


            case "shopping":
                initShopping();
                break;
        }
    }
);


// ========================================
// Disaster Builder Design v2
// ========================================


// ========================================
// カテゴリ定義
// ========================================

const CATEGORY_DESIGN = {
    "トイレ・洗面": { key: "hygiene", icon: "toilet" },
    "衛生用品": { key: "hygiene", icon: "medical" },
    "避難生活用品": { key: "life", icon: "blanket" },
    "避難・安全用品": { key: "evacuation", icon: "bag" },
    "情報・連絡": { key: "info", icon: "radio" },
    "高齢者・介護用品": { key: "senior", icon: "medical" },

    "飲料水": { key: "food", icon: "water" },
    "非常食": { key: "food", icon: "food" },
    "飲料水・食料": {
        key: "food",
        icon: "water"
    },

    "トイレ・衛生": {
        key: "hygiene",
        icon: "toilet"
    },

    "照明・電源": {
        key: "power",
        icon: "flashlight"
    },

    "防寒・生活": {
        key: "life",
        icon: "blanket"
    },

    "避難用品": {
        key: "evacuation",
        icon: "bag"
    },

    "医療・救急": {
        key: "medical",
        icon: "medical"
    },

    "情報・通信": {
        key: "info",
        icon: "radio"
    },

    "調理・生活用品": {
        key: "cooking",
        icon: "cooking"
    },

    "乳幼児用品": {
        key: "infant",
        icon: "baby"
    },

    "高齢者用品": {
        key: "senior",
        icon: "medical"
    },

    "ペット用品": {
        key: "pet",
        icon: "paw"
    }
};


// ========================================
// アイコン追加
// ========================================

Object.assign(iconPaths, {

    list:
        "M8 5H21 M8 12H21 M8 19H21 " +
        "M3 5H4 M3 12H4 M3 19H4",

    water:
        "M9 2H15V5L17 8V21H7V8L9 5Z " +
        "M7 11H17 M7 17H17 M9 5H15",

    food:
        "M3 12H21 " +
        "M5 12C5 17 8 20 12 20 " +
        "C16 20 19 17 19 12 " +
        "M8 22H16 M8 8L9 3 M14 8L15 3",

    toilet:
        "M3 3H10V12H3Z M3 12H21 " +
        "C21 17 17 19 13 19H8 " +
        "M8 19L7 22H18L16 19",

    tissue:
        "M3 10H21V21H3Z M8 10V6L12 3 " +
        "L17 6V10 M8 15H16",

    roll:
        "M8 4H17C21 4 21 20 17 20H8 " +
        "C3 20 3 4 8 4Z " +
        "M8 4C13 4 13 20 8 20 " +
        "M8 9C10 9 10 15 8 15 " +
        "C6 15 6 9 8 9",

    shoppingbag:
        "M4 8H20L21 22H3Z " +
        "M8 10V6A4 4 0 0 1 16 6V10",

    mask:
        "M5 7H19V17L12 20L5 17Z " +
        "M5 9C0 6 0 17 5 15 " +
        "M19 9C24 6 24 17 19 15 " +
        "M8 11H16 M8 15H16",

    bottle:
        "M9 3H15V7L18 10V22H6V10L9 7Z " +
        "M9 7H15 M6 13H18",

    flashlight:
        "M7 3H17V8L15 11V21H9V11L7 8Z " +
        "M7 8H17 M9 15H15",

    lantern:
        "M8 5V3H16V5 M5 5H19V8H5Z " +
        "M7 8V19H17V8 M5 19H19V22H5Z " +
        "M10 11V16 M14 11V16",

    battery:
        "M3 6H19V18H3Z M19 10H22V14H19 " +
        "M11 8L8 13H12L10 16",

    batteries:
        "M5 5H10V22H5Z M6 2H9V5 " +
        "M14 5H19V22H14Z M15 2H18V5",

    cable:
        "M4 3H9V8H4Z M6 8V15 " +
        "C6 23 18 23 18 15V10 " +
        "M15 5H21V10H15Z",

    blanket:
        "M4 5H17L20 8V21H4Z " +
        "M17 5V9H20 M7 12H17 M7 16H17",

    bed:
        "M3 4V21 M21 12V21 " +
        "M3 17H21 M3 10H8V15H3 " +
        "M8 10H18L21 13V17",

    heat:
        "M12 2V5 M12 19V22 " +
        "M2 12H5 M19 12H22 " +
        "M5 5L7 7 M17 17L19 19 " +
        "M5 19L7 17 M17 7L19 5 " +
        "M12 7A5 5 0 1 0 12 17 " +
        "A5 5 0 1 0 12 7",

    raincoat:
        "M8 3L3 8L6 14L8 12V22H16V12 " +
        "L18 14L21 8L16 3Z M12 5V22",

    gloves:
        "M6 21L3 12L5 10L8 13V4 " +
        "Q9 1 10 4V10V3Q11 0 12 3 " +
        "V10V4Q13 1 14 4V11V6 " +
        "Q16 3 17 6V15L15 21Z",

    towel:
        "M4 4H20V19H4Z M8 4V19 " +
        "M4 15H20",

    medical:
        "M3 6H21V21H3Z M8 6V3H16V6 " +
        "M12 10V17 M8.5 13.5H15.5",

    medicine:
        "M5 19C2 16 2 12 5 9L9 5 " +
        "C12 2 16 2 19 5 " +
        "C22 8 22 12 19 15L15 19 " +
        "C12 22 8 22 5 19Z M7 7L17 17",

    bandage:
        "M4 15L15 4Q18 1 21 4 " +
        "Q24 7 21 10L10 21 " +
        "Q7 24 4 21Q1 18 4 15Z " +
        "M9 10L14 15 M10 9L15 14",

    radio:
        "M3 8H21V21H3Z M5 8L19 2 " +
        "M6 12H12V17H6Z " +
        "M15 12H18 M15 16H18",

    note:
        "M5 3H19V21H5Z " +
        "M8 7H16 M8 11H16 M8 15H13",

    money:
        "M3 5H21V19H3Z " +
        "M9 8L12 12L15 8 " +
        "M12 12V17 M9 13H15 M9 15H15",

    cooking:
        "M3 11H21V21H3Z " +
        "M7 15H17 M8 8H16 " +
        "M10 8V4H14V8",

    gas:
        "M9 2H15V5L18 8V22H6V8L9 5Z " +
        "M6 11H18 M6 18H18",

    plate:
        "M12 2A10 10 0 1 0 12 22 " +
        "A10 10 0 1 0 12 2 " +
        "M12 7A5 5 0 1 0 12 17 " +
        "A5 5 0 1 0 12 7",

    baby:
        "M12 5A8 8 0 1 0 12 21 " +
        "A8 8 0 1 0 12 5 " +
        "M9 12H9.1 M15 12H15.1 " +
        "M9 16Q12 19 15 16 " +
        "M12 5Q16 1 12 1",

    diaper:
        "M3 5H21V13L16 22H8L3 13Z " +
        "M3 10L8 13 M21 10L16 13",

    paw:
        "M12 11C8 11 4 16 6 19 " +
        "C8 22 10 19 12 19 " +
        "C14 19 16 22 18 19 " +
        "C20 16 16 11 12 11Z " +
        "M5 6A2 3 0 1 0 5 12 " +
        "A2 3 0 1 0 5 6 " +
        "M10 2A2 3 0 1 0 10 8 " +
        "A2 3 0 1 0 10 2 " +
        "M15 2A2 3 0 1 0 15 8 " +
        "A2 3 0 1 0 15 2 " +
        "M20 6A2 3 0 1 0 20 12 " +
        "A2 3 0 1 0 20 6"
});


// ========================================
// 用品ごとのアイコン
// ========================================

const ITEM_DESIGN_ICONS = {

    "飲料水": "water",
    "非常食": "food",

    "携帯トイレ": "toilet",
    "ウェットティッシュ": "tissue",
    "トイレットペーパー": "roll",
    "ポリ袋": "shoppingbag",
    "マスク": "mask",
    "手指消毒用品": "bottle",
    "生理用品": "tissue",

    "懐中電灯": "flashlight",
    "LEDランタン": "lantern",
    "モバイルバッテリー": "battery",
    "乾電池": "batteries",
    "充電ケーブル": "cable",

    "アルミブランケット": "blanket",
    "毛布": "bed",
    "使い捨てカイロ": "heat",
    "レインコート": "raincoat",
    "軍手": "gloves",
    "タオル": "towel",

    "防災リュック": "bag",

    "救急セット": "medical",
    "常備薬・処方薬": "medicine",
    "絆創膏": "bandage",

    "携帯ラジオ": "radio",
    "緊急連絡先メモ": "note",
    "現金・小銭": "money",

    "カセットコンロ": "cooking",
    "カセットガス": "gas",
    "紙皿": "plate",
    "ラップ": "roll",

    "乳児用ミルク": "bottle",
    "紙おむつ": "diaper",
    "おしりふき": "tissue",
    "哺乳瓶・授乳用品": "bottle",

    "介護用品": "medical",
    "大人用おむつ": "diaper",

    "ペットフード": "paw",
    "ペット用飲料水": "water",
    "ペット用トイレ用品": "toilet",
    "ペット用キャリー": "bag"
};


// ========================================
// 共通デザイン関数
// ========================================

function getCategoryDesign(category) {

    return CATEGORY_DESIGN[category] || {
        key: "food",
        icon: "box"
    };
}


function createDesignIcon(name, className = "") {

    const wrapper = createElement("span", className);

    const lucideIconMap = {

        dashboard: "LayoutGrid",
        list: "List",

        water: "Droplets",
        food: "Utensils",

        toilet: "Bath",
        tissue: "Layers",
        roll: "Scroll",
        shoppingbag: "ShoppingBag",
        mask: "Shield",
        bottle: "BottleWine",

        flashlight: "Flashlight",
        lantern: "Lamp",
        battery: "BatteryCharging",
        batteries: "BatteryFull",
        cable: "Cable",

        blanket: "Bed",
        bed: "BedDouble",
        heat: "Sun",
        raincoat: "Shirt",
        gloves: "Hand",
        towel: "Layers",

        bag: "Backpack",

        medical: "BriefcaseMedical",
        medicine: "Pill",
        bandage: "Bandage",

        radio: "Radio",
        note: "NotebookPen",
        money: "Banknote",

        cooking: "CookingPot",
        gas: "Cylinder",
        plate: "CircleDot",

        baby: "Baby",
        diaper: "Baby",

        paw: "PawPrint",

        box: "Box",
        home: "House",
        calendar: "CalendarDays",
        check: "CircleCheck",
        cart: "ShoppingCart",
        history: "History",
        settings: "Settings"
    };

    const iconName = lucideIconMap[name] || "Box";

    const iconNode = window.lucide?.icons?.[iconName];

    if (iconNode && window.lucide?.createElement) {

        const svg = window.lucide.createElement(
            iconNode,
            {
                width: 24,
                height: 24,
                stroke: "currentColor",
                "stroke-width": 2,
                "aria-hidden": "true"
            }
        );

        wrapper.appendChild(svg);

    } else {

        // Lucideを読み込めなかった場合は
        // 既存のSVGアイコンを使用する

        const path = iconPaths[name] || iconPaths.box;

        wrapper.innerHTML = `
            <svg viewBox="0 0 24 24"
                 fill="none"
                 stroke="currentColor"
                 stroke-width="1.8"
                 stroke-linecap="round"
                 stroke-linejoin="round"
                 aria-hidden="true">
                <path d="${path}"/>
            </svg>
        `;
    }

    return wrapper;
}

function createDesignProgress(rate) {

    const progress = createElement("div", "progress");

    const fill = createElement("div", "progress-fill");

    const safeRate = Math.max(
        0,
        Math.min(100, Number(rate) || 0)
    );

    fill.style.width = `${safeRate}%`;

    progress.setAttribute("role", "progressbar");
    progress.setAttribute("aria-valuemin", "0");
    progress.setAttribute("aria-valuemax", "100");
    progress.setAttribute(
        "aria-valuenow",
        String(Math.round(safeRate))
    );

    progress.appendChild(fill);

    return progress;
}


function getItemPreparationRate(item) {

    if (Number(item.quantity) <= 0) {
        return 100;
    }

    return Math.max(
        0,
        Math.min(
            100,
            (
                Number(item.quantity) -
                Number(item.shortage)
            ) / Number(item.quantity) * 100
        )
    );
}


function renderOverallReadinessV2(items) {

    const total = items.length;

    const completed = items.filter(
        item => Number(item.shortage) <= 0
    ).length;

    const rate = total
        ? Math.round(completed / total * 100)
        : 0;

    setText(
        "overall-rate",
        total ? `${rate}%` : "-"
    );

    setText(
        "overall-detail",
        `${total}種類のうち${completed}種類を準備できています。`
    );

    const ring = byId("readiness-ring");

    ring.style.setProperty(
        "--rate",
        `${rate}%`
    );
}


// ========================================
// 優先用品カード
// ========================================

const DASHBOARD_ESSENTIALS = ["飲料水", "主食", "携帯トイレ"];
const DASHBOARD_PRIORITIES = new Map([
    ["懐中電灯", "停電対策"],
    ["モバイルバッテリー", "通信手段の確保"],
    ["携帯ラジオ", "災害情報の収集"],
    ["救急セット", "けがへの備え"],
    ["カセットコンロ", "調理手段の確保"],
    ["LEDランタン", "室内の照明"],
    ["乾電池", "予備電源"],
    ["ウェットティッシュ", "断水・衛生対策"],
    ["防災リュック", "緊急避難"],
    ["アルミブランケット", "体温の維持"],
    ["常備薬・処方薬", "健康管理"],
    ["トイレットペーパー", "生活必需品"]
]);

const DASHBOARD_GROUPS = {
    infant: "乳幼児の備え",
    senior: "高齢者・介護の備え",
    pet: "ペットの備え"
};

function dashboardSupplyImage(item, featured) {
    const visual = createElement("div", "dashboard-supply-image");
    const fallback = () => {
        const design = getCategoryDesign(item.category);
        visual.dataset.category = design.key;
        visual.replaceChildren(createDesignIcon(ITEM_DESIGN_ICONS[item.name] || design.icon, "category-icon"));
    };

    const filename = COMMON_ITEM_IMAGES[item.name];
    if (filename) {
        const image = createElement("img");
        image.alt = "";
        image.width = featured ? 64 : 40;
        image.height = image.width;
        image.src = `/static/images/items/${filename}`;
        image.addEventListener("error", fallback, { once: true });
        visual.appendChild(image);
    } else {
        fallback();
    }

    return visual;
}

function dashboardSupplyCard(item, scope, featured) {
    const card = createElement(featured ? "article" : "a", "priority-card");
    card.dataset.item = item.name === "主食" ? "非常食" : item.name;
    const canChoose = item.shortage > 0 && item.product_options?.some(product => product.selectable);
    const href = shoppingUrl({ view: "all", storage: scope, item: item.id });
    const leadToItem = link => {
        link.href = href;
        link.addEventListener("click", event => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            openPurchasePlanForItem(item.id, scope);
        });
    };

    const body = createElement("div", "priority-card-body");
    const heading = createElement("div", "priority-card-heading");
    const title = createElement("div");
    title.appendChild(createElement("h3", "", item.name === "主食" ? "非常食" : item.name));
    if (!featured) {
        const purpose = DASHBOARD_PRIORITIES.get(item.name) || DASHBOARD_GROUPS[item.condition_type];
        title.appendChild(createElement("p", "priority-purpose", purpose));
    }
    heading.append(dashboardSupplyImage(item, featured), title);
    body.appendChild(heading);

    const complete = item.shortage <= 0;
    const status = createElement("div", `priority-status ${complete ? "text-success" : "text-shortage"}`,
        complete ? "準備完了" : `あと${format(item.shortage)}${item.unit}`);
    const ratio = createElement("span", "priority-ratio",
        `${format(item.owned)} / ${format(item.quantity)}${item.unit}`);
    ratio.setAttribute("aria-label", `所有${format(item.owned)}${item.unit}、必要${format(item.quantity)}${item.unit}`);
    const footer = createElement("div", "priority-card-footer");
    footer.appendChild(ratio);

    if (featured) {
        const amounts = createElement("div", "priority-card-footer");
        amounts.append(status, createElement("div", "priority-required", `必要 ${format(item.quantity)}${item.unit}`));
        const progress = createDesignProgress(getItemPreparationRate(item));
        progress.setAttribute("aria-label", `${item.name}の準備率`);
        const link = createElement("a", "button button-outline",
            canChoose ? "用品を確認・商品を選ぶ" : "用品を確認する"
        );
        leadToItem(link);
        link.setAttribute("aria-label", `${item.name}の${link.textContent}`);
        footer.appendChild(link);
        body.append(amounts, progress, footer);
    } else {
        leadToItem(card);
        footer.appendChild(status);
        body.appendChild(footer);
    }

    if (featured) card.addEventListener("click", event => {
        if (event.target.closest("a, button") || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        openPurchasePlanForItem(item.id, scope);
    });
    card.appendChild(body);
    return card;
}

function renderDashboardSupplies(items, scope) {
    const scoped = scope === "all" ? items : items.map(item => ({
        ...item,
        quantity: item[`${scope}_required`],
        owned: item[`${scope}_owned`],
        shortage: item[`${scope}_shortage`]
    }));
    const required = scoped.filter(item => item.quantity > 0);
    const byName = new Map(required.map(item => [item.name, item]));
    const essentials = DASHBOARD_ESSENTIALS.map(name => byName.get(name)).filter(Boolean);
    const priorityRank = { essential: 0, recommended: 1, optional: 2 };
    const personal = required.filter(item => Object.hasOwn(DASHBOARD_GROUPS, item.condition_type))
        .sort((a, b) => (priorityRank[a.priority] ?? 3) - (priorityRank[b.priority] ?? 3));
    const general = [...DASHBOARD_PRIORITIES.keys()].map(name => byName.get(name)).filter(Boolean);
    const other = [...new Set([...personal, ...general])].slice(0, DASHBOARD_PRIORITIES.size);

    for (const [id, list, featured] of [
        ["priority-items", essentials, true],
        ["other-priority-items", other, false]
    ]) {
        const cards = list.map(item => dashboardSupplyCard(item, scope, featured));
        byId(id).replaceChildren(...(cards.length ? cards : [createElement("p", "muted", "この表示対象に該当する用品はありません。")]));
    }
    byId("all-supplies-link").href = shoppingUrl({ view: "all", storage: scope });
}

// ========================================
// カテゴリ別準備状況
// ========================================

function renderCategoryProgress(items) {

    const container = byId("category-progress");

    container.replaceChildren();

    const categories = new Map();

    items.forEach(item => {

        if (!categories.has(item.category)) {

            categories.set(
                item.category,
                {
                    total: 0,
                    completed: 0
                }
            );
        }

        const category = categories.get(item.category);

        category.total++;

        if (Number(item.shortage) <= 0) {

            category.completed++;
        }
    });

    categories.forEach((category, name) => {

        const design = getCategoryDesign(name);

        const rate = Math.round(
            category.completed / category.total * 100
        );

        const card = createElement(
            "a",
            "dashboard-category-card"
        );

        card.dataset.category = design.key;

        card.href = shoppingUrl({ view: "all", category: name });

        card.append(

            createDesignIcon(
                design.icon,
                "category-icon"
            ),

            createElement(
                "div",
                "dashboard-category-name",
                name
            ),

            createElement(
                "div",
                "dashboard-category-count",
                `${category.completed} / ` +
                `${category.total}種類 準備完了`
            ),

            createDesignProgress(rate)
        );

        container.appendChild(card);
    });
}


// ========================================
// ダッシュボード初期化
// ========================================

let dashboardItems = [];

function renderDashboardCalculation(items) {
    dashboardItems = items;
    setText("dashboard-readiness-note", readinessNote(items, "all"));
    const home = preparationItems(items, "home");
    const go = preparationItems(items, "go");
    const readiness = [...new Set([...home, ...go])];
    renderOverallReadinessV2(readiness);
    renderPreparationRate(home, "home");
    renderPreparationRate(go, "go");
    renderCategoryProgress(readiness);
    const scope = document.querySelector('[data-dashboard-storage][aria-pressed="true"]')?.dataset.dashboardStorage || "all";
    renderDashboardSupplies(items.filter(item => item.quantity > 0), scope);
}

async function initDashboard() {
    renderHousehold();
    window.addEventListener("pageshow", event => {
        if (event.persisted) window.location.reload();
    });

    try {
        renderDashboardCalculation((await fetchCalculation()).items);
        document.querySelectorAll("[data-dashboard-storage]").forEach(button => {
            button.addEventListener("click", () => {
                document.querySelectorAll("[data-dashboard-storage]").forEach(filter =>
                    filter.setAttribute("aria-pressed", String(filter === button)));
                renderDashboardSupplies(dashboardItems.filter(item => item.quantity > 0), button.dataset.dashboardStorage);
            });
        });
    } catch (error) {
        showError(error.message);
        byId("priority-items").replaceChildren();
    }
}

// ========================================
// Disaster Builder v3
// 複数商品の購入構成
// ========================================

const PURCHASE_PLAN_KEY =
    "disaster_builder_purchase_plan_v1";

let purchasePlansV3 = loadObject(
    PURCHASE_PLAN_KEY
);


// ========================================
// 購入数の正規化
// ========================================

function normalizePlanCountV3(value) {

    const number = Number(value);

    if (!Number.isFinite(number)) {
        return 0;
    }

    return Math.max(
        0,
        Math.min(99999, Math.floor(number))
    );
}


// ========================================
// 保存済みの商品構成を取得
// ========================================

const FOOD_PLAN_ID = "emergency-food";
const FOOD_MIGRATION_KEY = "disaster_builder_food_migration_v1";

function migrateLegacyFood(result) {
    const migration = loadObject(FOOD_MIGRATION_KEY);
    if (!result.legacy_food_id || migration.resetUnclassified) return false;
    const legacyId = String(result.legacy_food_id);
    if (migration.completed) {
        resetUnclassifiedFood(legacyId);
        return true;
    }
    const main = result.items.find(item => item.name === "主食");
    if (!main) return false;
    const food = result.items.filter(item => item.category === "非常食");
    const known = new Map(food.flatMap(item => item.product_options
        .filter(product => product.billing_item_id === item.id && product.quantity_per_package > 0)
        .map(product => [product.name, String(item.id)])));
    const itemIdFor = lot => String(lot.itemId) === legacyId ? known.get(lot.name) : undefined;
    const migrateLot = lot => {
        const itemId = itemIdFor(lot);
        return itemId ? { ...lot, itemId } : lot;
    };
    const migrateHistory = record => {
        const detail = record.before || record.after || record;
        const itemId = itemIdFor({ ...detail, itemId: record.itemId, name: detail.name || record.productName });
        if (!itemId) return record;
        return {
            ...record,
            itemId,
            ...(record.before ? { before: migrateLot(record.before) } : {}),
            ...(record.after ? { after: migrateLot(record.after) } : {})
        };
    };
    const rawBackpacks = localStorage.getItem(BP_STORAGE_KEY);
    const inventory = rawBackpacks === null ? null : JSON.parse(rawBackpacks);
    const bags = Array.isArray(inventory) ? inventory : inventory?.bags;
    const oldPlan = purchasePlansV3[legacyId];
    const original = loadObject(FOOD_MIGRATION_KEY);
    if (!original.backup) {
        const legacyOnly = records => records.filter(record => String(record.itemId) === legacyId);
        saveObject(FOOD_MIGRATION_KEY, { backup: {
            stock: { lots: legacyOnly(stockData.lots), history: legacyOnly(stockData.history) },
            backpacks: (bags || []).map(bag => ({
                id: bag.id, lots: legacyOnly(bag.lots || []), history: legacyOnly(bag.history || [])
            })).filter(bag => bag.lots.length || bag.history.length),
            oldPlan, oldSingle: selectedProducts[legacyId],
            homeOwned: loadOwned(HOME_KEY)[legacyId], goOwned: loadOwned(GO_KEY)[legacyId],
            usedGo: inventory?.consumedExisting?.[legacyId]
        } });
    }
    const movedIds = stockData.lots.map(itemIdFor).filter(Boolean);
    if (movedIds.length || stockData.history.some(record => migrateHistory(record) !== record)) {
        stockSave({
            ...stockData,
            lots: stockData.lots.map(migrateLot),
            history: stockData.history.map(migrateHistory),
            managedIds: [...new Set([...stockData.managedIds, ...movedIds])]
        });
    }
    if (bags?.some(bag => bag.lots?.some(itemIdFor) || bag.history?.some(record => migrateHistory(record) !== record))) {
        let reassignedGo = 0;
        const movedBags = bags.map(bag => ({
            ...bag,
            lots: (bag.lots || []).map(lot => {
                const moved = migrateLot(lot);
                if (moved === lot || lot.source !== "existing-go") return moved;
                reassignedGo += Number(lot.quantity);
                return { ...moved, source: "migrated-food" };
            }),
            ...(bag.history ? { history: bag.history.map(migrateHistory) } : {})
        }));
        const consumedExisting = { ...inventory.consumedExisting };
        if (reassignedGo) consumedExisting[legacyId] = roundCarryQuantity((consumedExisting[legacyId] || 0) + reassignedGo);
        saveObject(BP_STORAGE_KEY, { ...(Array.isArray(inventory) ? {} : inventory), bags: movedBags, consumedExisting });
    }
    if (!purchasePlansV3[FOOD_PLAN_ID]) {
        const legacyProduct = main.product_options.find(product => product.id === selectedProducts[legacyId]);
        const counts = oldPlan ? (oldPlan.mode === "manual" ? oldPlan.counts : {}) :
            legacyProduct ? { [legacyProduct.id]: Math.ceil(main.shortage / legacyProduct.original_quantity) } : {};
        if (Object.keys(counts || {}).length) savePurchasePlanV3(FOOD_PLAN_ID, counts);
    }
    saveObject(FOOD_MIGRATION_KEY, { ...loadObject(FOOD_MIGRATION_KEY), completed: true, legacyId });
    resetUnclassifiedFood(legacyId);
    return true;
}

function resetUnclassifiedFood(legacyId) {
    const keep = record => String(record.itemId) !== legacyId;
    const { lots, history, managedIds } = stockData;
    const remainingLots = lots.filter(keep);
    const remainingHistory = history.filter(keep);
    const remainingIds = managedIds.filter(id => String(id) !== legacyId);
    if (remainingLots.length !== lots.length || remainingHistory.length !== history.length || remainingIds.length !== managedIds.length) {
        stockSave({ ...stockData, lots: remainingLots, history: remainingHistory, managedIds: remainingIds });
    }

    const raw = localStorage.getItem(BP_STORAGE_KEY);
    if (raw !== null) {
        const inventory = JSON.parse(raw);
        const bags = Array.isArray(inventory) ? inventory : inventory.bags;
        const consumed = { ...inventory.consumedExisting };
        if (Object.hasOwn(consumed, legacyId) || bags.some(bag => bag.lots?.some(lot => !keep(lot)) ||
            bag.history?.some(entry => !keep(entry)))) {
            delete consumed[legacyId];
            saveObject(BP_STORAGE_KEY, {
                ...(Array.isArray(inventory) ? {} : inventory),
                bags: bags.map(bag => ({
                    ...bag,
                    ...(bag.lots ? { lots: bag.lots.filter(keep) } : {}),
                    ...(bag.history ? { history: bag.history.filter(keep) } : {})
                })),
                consumedExisting: consumed
            });
        }
    }
    for (const key of [HOME_KEY, GO_KEY, PRODUCT_KEY, PURCHASE_PLAN_KEY]) {
        const data = loadObject(key);
        if (!Object.hasOwn(data, legacyId)) continue;
        delete data[legacyId];
        saveObject(key, data);
    }
    delete ownedHome[legacyId];
    delete selectedProducts[legacyId];
    purchasePlansV3 = loadObject(PURCHASE_PLAN_KEY);
    saveObject(FOOD_MIGRATION_KEY, { completed: true, legacyId, resetUnclassified: true });
}

async function renderFoodHistory() {
    try {
        const result = await fetchCalculation();
        const foods = new Map(result.items.filter(item => item.category === "非常食").map(item => [String(item.id), item.name]));
        const entries = [
            ...stockData.history,
            ...(loadBackpackInventory().bags || []).flatMap(bag => bag.history || [])
        ].filter(entry => foods.has(String(entry.itemId)));
        const container = byId("food-history");
        if (!entries.length || !container) return;
        container.hidden = false;
        const list = createElement("ul");
        for (const entry of entries.sort((a, b) => String(b.timestamp).localeCompare(String(a.timestamp)))) {
            const label = foods.get(String(entry.itemId));
            const details = entry.after || entry.before || entry;
            const action = ({ add: "登録", edit: "編集", consume: "消費", discard: "廃棄", delete: "削除" })[entry.action] || entry.action;
            list.appendChild(createElement("li", "", [String(entry.timestamp || "").slice(0, 10), label,
                details.name || entry.productName, action,
                entry.quantity != null ? format(entry.quantity) : entry.quantityChange != null ? format(entry.quantityChange) : ""
            ].filter(Boolean).join(" · ")));
        }
        container.appendChild(list);
    } catch (error) {
        showError(error.message);
    }
}

function getPurchasePlanCountsV3(item) {
    const saved = purchasePlansV3[item.category === "非常食" ? FOOD_PLAN_ID : item.id];
    if (saved) {
        return saved.mode === "manual" ? { ...saved.counts } : {};
    }

    // 旧形式で利用者が明示的に選んだ商品だけを引き継ぐ。
    const legacyId = selectedProducts[item.id];
    const product = (item.product_options || []).find(option => option.id === legacyId);
    return product && product.quantity_per_package > 0
        ? { [product.id]: Math.ceil(item.shortage / product.quantity_per_package) }
        : {};
}


// ========================================
// 商品構成の集計
// ========================================

function calculatePurchasePlanV3(item, counts) {

    let quantity = 0;
    let knownTotal = 0;
    let hasUnknownPrice = false;
    let hasSample = false;
    const batteries = {};

    const products = [];

    (item.product_options || []).forEach(product => {

        const count = normalizePlanCountV3(
            counts[product.id]
        );

        if (count <= 0) {
            return;
        }

        const purchaseQuantity =
            count * product.quantity_per_package;

        const chargeHere = product.billing_item_id == null || product.billing_item_id === item.id;
        const subtotal = chargeHere && product.price != null ? count * product.price : null;

        quantity += purchaseQuantity;
        if (product.battery_spec) batteries[product.battery_spec] = (batteries[product.battery_spec] || 0) + purchaseQuantity;

        if (chargeHere && subtotal === null) hasUnknownPrice = true;
        if (subtotal !== null) knownTotal += subtotal;

        if (product.is_sample) {
            hasSample = true;
        }

        products.push({

            ...product,

            packages: count,

            purchase_quantity: purchaseQuantity,

            subtotal: subtotal,
            shared_charge: !chargeHere
        });
    });

    const shortage = Number(item.shortage);
    const batteryNeeds = {};
    for (const scope of ["home", "go"]) {
        for (const row of item.battery_rows?.[scope] || []) {
            batteryNeeds[row.spec] = (batteryNeeds[row.spec] || 0) + row.shortage;
        }
    }
    const batteryRemaining = Object.entries(batteryNeeds).reduce((sum, [spec, need]) =>
        sum + Math.max(0, need - (batteries[spec] || 0)), 0);

    return {

        products: products,

        quantity: quantity,

        shortage: shortage,

        remaining: Math.max(
            0,
            item.battery_rows?.home ? batteryRemaining : shortage - quantity
        ),

        surplus: Math.max(
            0,
            quantity - shortage
        ),

        knownTotal: knownTotal,

        total: hasUnknownPrice
            ? null
            : knownTotal,

        batteryNeeds,
        batteries,
        hasUnknownPrice: hasUnknownPrice,

        hasSample: hasSample
    };
}


// ========================================
// 商品構成の保存
// ========================================

function savePurchasePlanV3(itemId, counts) {

    const cleanCounts = {};

    Object.entries(counts).forEach(([id, value]) => {

        const count = normalizePlanCountV3(value);

        if (count > 0) {
            cleanCounts[id] = count;
        }
    });

    const next = {

        ...loadObject(PURCHASE_PLAN_KEY),

        [itemId]: {

            mode: "manual",
            counts: cleanCounts
        }
    };

    saveObject(
        PURCHASE_PLAN_KEY,
        next
    );

    purchasePlansV3 = next;
}


// ========================================
// 購入予定金額を計算結果に反映
// ========================================

function updatePurchaseCounts(item, changes) {
    const key = item.category === "非常食" ? FOOD_PLAN_ID : item.id;
    purchasePlansV3 = loadObject(PURCHASE_PLAN_KEY);
    savePurchasePlanV3(key, { ...getPurchasePlanCountsV3(item), ...changes });
    return getPurchasePlanCountsV3(item);
}

function applyPurchasePlansV3(result) {

    let knownTotal = 0;
    let hasUnknownPrice = false;
    let hasSample = false;
    let remainingItemCount = 0;

    result.items.forEach(item => {

        const counts = getPurchasePlanCountsV3(item);

        const summary = calculatePurchasePlanV3(
            item,
            counts
        );

        item.purchase_plan = {

            counts: counts,

            ...summary
        };

        const managed = Object.keys(item.management || {}).length === 0 ||
            Object.values(item.management).some(scope => scope.managed);
        if (!managed) return;
        knownTotal += summary.knownTotal;

        if (summary.hasUnknownPrice) {
            hasUnknownPrice = true;
        }

        if (summary.hasSample) {
            hasSample = true;
        }

        if (summary.remaining > 0.000001) {
            remainingItemCount++;
        }
    });

    result.known_total_price = knownTotal;

    result.total_price = hasUnknownPrice
        ? null
        : knownTotal;

    result.has_unpriced_items = hasUnknownPrice;

    result.has_sample_products = hasSample;

    result.remaining_purchase_items =
        remainingItemCount;

    return result;
}


// ========================================
// 商品画像
// ========================================

function createPlanProductImageV3(item, product) {
    const filename = COMMON_ITEM_IMAGES[item.name];
    const sources = [
        safeUrl(product.image_url),
        filename && `/static/images/items/${filename}`
    ].filter(Boolean);

    function categoryIcon() {
        return createDesignIcon(getCategoryDesign(item.category).icon, "plan-product-placeholder");
    }

    if (!sources.length) return categoryIcon();

    const image = createElement("img", "plan-product-image");
    image.alt = product.name;
    image.loading = "lazy";
    image.addEventListener("error", () => {
        if (sources.length) {
            image.src = sources.shift();
        } else {
            image.replaceWith(categoryIcon());
        }
    });
    image.src = sources.shift();
    return image;
}


// ========================================
// 集計用の行
// ========================================

function renderPlanSummaryV3(container, item, summary) {
    container.replaceChildren();
    const metrics = createElement("div", "plan-summary-metrics");
    function createMetric(label, value, color = "") {
        const metric = createElement("div", "plan-summary-metric");
        metric.append(
            createElement("div", "plan-summary-metric-label", label),
            createElement("div", `plan-summary-metric-value ${color}`, `${format(value)}${item.unit}`)
        );
        return metric;
    }
    metrics.append(createMetric("不足数量", summary.shortage), createMetric("購入予定", summary.quantity));
    for (const spec of new Set([...Object.keys(summary.batteryNeeds || {}), ...Object.keys(summary.batteries || {})])) {
        const need = summary.batteryNeeds[spec] || 0;
        const units = summary.batteries[spec] || 0;
        metrics.append(createMetric(`${spec} 購入予定／残り不足`, `${units}本／${Math.max(0, need - units)}本`));
    }
    if (summary.remaining > 0.000001) {
        metrics.append(createMetric("購入後の不足", summary.remaining, "text-shortage"));
    } else if (summary.surplus > 0.000001) {
        metrics.append(createMetric("購入後の余剰", summary.surplus, "text-success"));
    } else {
        metrics.append(createMetric("購入後の不足", 0, "text-success"));
    }
    container.append(metrics);
    const rate = summary.shortage > 0 ? summary.quantity / summary.shortage * 100 : 100;
    const progress = createDesignProgress(Math.min(100, Math.max(0, rate)));
    progress.classList.add("plan-summary-progress");
    container.append(progress);
    const totalRow = createElement("div", "plan-summary-total-v4");
    const totalInfo = createElement("div", "plan-summary-total-info");
    totalInfo.append(createElement("div", "plan-summary-total-label", summary.hasUnknownPrice ? "購入総額（判明分）" : "購入総額"));
    if (summary.hasUnknownPrice) totalInfo.append(createElement("div", "plan-summary-total-note", "価格未登録の商品を含みます"));
    if (summary.hasSample) totalInfo.append(createElement("div", "plan-summary-total-note", "仮商品・仮価格を含みます"));
    totalRow.append(totalInfo, createElement("div", "plan-summary-total-value", yen(summary.knownTotal)));
    container.append(totalRow);
}

// ========================================
// 選択済み商品を表示
// ========================================

function createPlanProductRowV3(item, product) {

    const row = createElement("div", "plan-product-row shopping-product-row");

    const info = createElement(
        "div",
        "plan-product-info"
    );

    info.append(
        createElement("div", "plan-product-name", product.name),
        createElement("div", "plan-product-description", `単価 ${yen(product.price)}`)
    );

    if (product.is_sample) {

        info.appendChild(

            createElement(
                "div",
                "plan-product-description sample-note",
                "仮商品・仮価格"
            )
        );
    }
    if (product.inactive) info.append(createElement("div", "plan-product-description muted", "購入候補から除外済み"));

    row.append(

        createPlanProductImageV3(item, product),

        info,

        createElement(
            "div",
            "plan-product-price",
            yen(product.subtotal)
        )
    );

    return row;
}


// ========================================
// 詳細ダイアログ描画
// ========================================

function shoppingUrl(params = {}) {
    const query = new URLSearchParams(params);
    return query.size ? `/shopping?${query}` : "/shopping";
}

function createPurchasePlanButton(item, scope, onSaved) {
    const hasPlan = () => calculatePurchasePlanV3(item, getPurchasePlanCountsV3(item)).products.length > 0;


    const button = createElement("button", "button button-outline");
    const updateLabel = () => { button.textContent = hasPlan() ? "商品構成を変更" : "商品を選ぶ"; };
    button.type = "button";
    updateLabel();
    button.addEventListener("click", () => openPurchasePlanForItem(item.id, scope, async () => {
        updateLabel();
        await onSaved?.();
    }));
    return button;
}

function syncDetailsInventory(result) {
    stockCatalog = result.items;
    stockItems = managedStockItems(result.items, "home");
    stockSupplemental = result.items.filter(item => item.supplemental);
    bpCatalog = result.items;
    bpItems = managedStockItems(result.items, "go");
    if (!byId("bp-items")) bpBags = loadBackpackInventory().bags || [];
}

async function refreshItemDetailsPage() {
    const result = await fetchCalculation();
    syncDetailsInventory(result);
    if (byId("stock-items")) stockRender();
    if (byId("bp-items")) bpRender();
    if (byId("readiness-ring")) renderDashboardCalculation(result.items);
    const dialog = byId("product-plan-dialog");
    if (dialog?.open) {
        const item = result.items.find(row => String(row.id) === dialog.dataset.itemId);
        if (item) dialog.refreshInventory(item);
        await dialog.onInventoryChanged?.();
    }
}

function createProductStoreLink(value) {
    const url = safeUrl(value);
    if (!url) return null;
    const host = new URL(url, location.origin).hostname;
    const label = /(^|\.)amazon\./.test(host) ? "Amazonで見る" :
        /(^|\.)rakuten\./.test(host) ? "楽天で見る" : "購入先を見る";
    const link = createElement("a", "button", label);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer sponsored";
    return link;
}

function renderPurchaseCoverage(container, item, plan) {
    container.replaceChildren();
    const unit = item.unit;
    const metrics = createElement("div", "item-detail-quantities");
    for (const [label, quantity, style] of [
        ["必要数量", item.quantity, ""], ["所有数量", item.owned, "is-owned"],
        ["不足数量", item.shortage, "text-shortage"], ["購入予定", plan.quantity, "is-planned"],
        ["購入後の残り不足", plan.remaining, "text-shortage"],
    ]) {
        const metric = createElement("div", style);
        metric.append(createElement("span", "", label), createElement("strong", "", `${format(quantity)}${unit}`));
        metrics.append(metric);
    }
    const track = createElement("div", "item-detail-progress");
    track.setAttribute("aria-hidden", "true");
    const need = Number(item.quantity);
    const owned = need ? Math.max(0, need - item.shortage) / need : 0;
    const planned = need ? Math.max(0, item.shortage - plan.remaining) / need : 0;
    for (const [style, ratio] of [["is-owned", owned], ["is-planned", planned]]) {
        const bar = createElement("span", style);
        bar.style.width = `${Math.min(1, ratio) * 100}%`;
        track.append(bar);
    }
    const legend = createElement("div", "item-detail-legend");
    for (const [style, text] of [["is-owned", "所有済み"], ["is-planned", "購入予定"], ["is-missing", "未確保"]]) {
        legend.append(createElement("span", style, text));
    }
    container.append(metrics, track, legend);
}

function receivedProductLots(lot, arrival) {
    const { product, packages, item } = arrival;
    const components = Object.entries(product.food_components || {});
    const entries = components.length ? components : [[String(item.id), { quantity: product.quantity_per_package }]];
    return entries.map(([itemId, component]) => ({
        ...lot, id: itemId === String(item.id) ? lot.id : stockNewId(), itemId,
        ...(lot.unit && itemId !== String(item.id) ? {
            unit: bpCatalog.find(row => String(row.id) === itemId)?.go_unit,
            unitWeightKg: null, unitVolumeL: null,
        } : {}),
        quantity: stockQuantity(packages * component.quantity), productId: product.id,
        imageUrl: product.image_url || lot.imageUrl || "", bundleId: components.length > 1 ? lot.id : undefined,
    }));
}

function saveReceivedInventory(arrival, saveInventory, lots) {
    const { product, item, packages } = arrival;
    const key = item.category === "非常食" ? FOOD_PLAN_ID : item.id;
    const originalPlan = localStorage.getItem(PURCHASE_PLAN_KEY);
    const originalDetails = localStorage.getItem(STOCK_LOT_DETAILS_KEY);
    const current = loadObject(PURCHASE_PLAN_KEY)[key];
    const counts = current ? { ...current.counts } : getPurchasePlanCountsV3(item);
    const available = normalizePlanCountV3(counts[product.id]);
    if (!Number.isInteger(packages) || packages < 1 || packages > available) {
        throw new Error("購入予定数が変わりました。到着セット数を指定し直してください。");
    }
    try {
        if (product.battery_spec) {
            const details = loadObject(STOCK_LOT_DETAILS_KEY);
            for (const lot of lots) details[lot.id] = { ...details[lot.id], spec: product.battery_spec };
            saveObject(STOCK_LOT_DETAILS_KEY, details);
        }
        counts[product.id] = available - packages;
        savePurchasePlanV3(key, counts);
        saveInventory();
    } catch (error) {
        for (const [storageKey, value] of [[PURCHASE_PLAN_KEY, originalPlan], [STOCK_LOT_DETAILS_KEY, originalDetails]]) {
            if (value === null) localStorage.removeItem(storageKey);
            else localStorage.setItem(storageKey, value);
        }
        purchasePlansV3 = loadObject(PURCHASE_PLAN_KEY);
        throw error;
    }
}

function openArrivalDialog(item, product, scope, onSaved) {
    const planned = normalizePlanCountV3(getPurchasePlanCountsV3(item)[product.id]);
    if (!planned) return;
    const dialog = createElement("dialog", "stock-dialog arrival-dialog");
    const form = createElement("form");
    const title = createElement("h2", "", "届いた商品を登録");
    title.id = "arrival-title";
    dialog.setAttribute("aria-labelledby", title.id);
    const heading = createElement("div", "plan-product-row");
    heading.append(createPlanProductImageV3(item, product),
        createElement("strong", "plan-product-info", product.name));

    function field(label, control) {
        const wrapper = createElement("label", "", label);
        wrapper.append(control);
        return wrapper;
    }

    const packages = createElement("input");
    packages.type = "number";
    packages.min = "1";
    packages.step = "1";
    packages.max = String(planned);
    packages.value = packages.max;
    packages.required = true;
    const destination = createElement("select");
    const bags = loadBackpackInventory().bags || [];
    destination.append(new Option("自宅備蓄", "home"), ...bags.map(bag => new Option(bag.name, bag.id)));
    if (scope === "go" && bags.length) destination.value = bags[0].id;
    const purchased = createElement("input");
    purchased.type = "date";
    purchased.value = stockToday();
    const expiryMode = createElement("select");
    expiryMode.append(new Option("未確認", "unknown"), new Option("日付を指定", "date"), new Option("期限なし", "none"));
    const expiry = createElement("input");
    expiry.type = "date";
    const expiryField = field("期限日", expiry);
    const location = createElement("input");
    const locationField = field("保管場所（任意）", location);
    const quantity = createElement("output");
    quantity.setAttribute("aria-live", "polite");
    const components = Object.entries(product.food_components || {});
    const errorText = createElement("p", "error");
    errorText.setAttribute("role", "alert");
    const actions = createElement("div", "stock-dialog-actions");
    const cancel = createElement("button", "button button-outline", "キャンセル");
    cancel.type = "button";
    cancel.addEventListener("click", () => dialog.close());
    const submit = createElement("button", "button", "備蓄に登録する");
    submit.type = "submit";
    actions.append(cancel, submit);

    function updateFields() {
        const home = destination.value === "home";
        const targetUnit = home ? item.home_unit : item.go_unit;
        const incompatible = targetUnit && targetUnit !== item.unit;
        submit.disabled = Boolean(incompatible);
        errorText.textContent = incompatible ? "この商品は登録先の管理単位と一致しません。" : "";
        const count = packages.validity.valid ? Number(packages.value) : 0;
        quantity.textContent = components.length
            ? components.map(([, part]) => `${part.item} ${format(count * part.quantity)}${part.item === "主食" ? "食" : "食分"}`).join(" ／ ")
            : `${format(count * product.quantity_per_package)}${item.unit}`;
        locationField.hidden = !home;
        expiryField.hidden = expiryMode.value !== "date";
        expiry.required = !expiryField.hidden;
    }
    packages.addEventListener("input", updateFields);
    destination.addEventListener("change", updateFields);
    expiryMode.addEventListener("change", updateFields);
    form.append(title, heading, createElement("p", "muted", `購入予定 ${format(planned)}セット`),
        field("到着セット数", packages), field("備蓄登録数量", quantity),
        field("登録先", destination), field("購入日", purchased), field("期限管理", expiryMode),
        expiryField, locationField, errorText, actions);

    form.addEventListener("submit", async event => {
        event.preventDefault();
        if (submit.disabled) return;
        const expiryDate = expiryMode.value === "date" ? expiry.value : "";
        if (purchased.value && expiryDate && expiryDate < purchased.value) {
            errorText.textContent = "期限日が購入日より前になっています。";
            return;
        }
        const home = destination.value === "home";
        const now = new Date().toISOString();
        const arrival = { product, item, packages: Number(packages.value) };
        const lots = receivedProductLots({
            id: stockNewId(), name: product.name, purchased: purchased.value, expiry: expiryDate,
            expiryMode: expiryMode.value, createdAt: now, updatedAt: now,
            ...(home ? { location: location.value.trim() } : {
                unit: item.go_unit || item.unit, unitWeightKg: null, unitVolumeL: null, source: "new"
            })
        }, arrival);
        try {
            if (home) {
                const ids = new Set(lots.map(lot => lot.itemId));
                stockMigrate(stockCatalog.filter(row => ids.has(String(row.id))));
                const next = stockClone(stockData);
                next.lots.push(...lots);
                next.managedIds = [...new Set([...next.managedIds, ...ids])];
                for (const lot of lots) next.history.push({
                    id: stockNewId(), itemId: lot.itemId, action: "add", before: null, after: lot,
                    quantityChange: lot.quantity, timestamp: now
                });
                saveReceivedInventory(arrival, () => stockSave(next), lots);
            } else {
                const next = loadBackpackInventory().bags || [];
                const bag = next.find(entry => entry.id === destination.value);
                if (!bag) throw new Error("登録先のリュックが見つかりません。");
                bag.lots.push(...lots);
                bag.updatedAt = now;
                for (const lot of lots) bpRecordHistory(bag, "add", lot, lot.quantity, now);
                saveReceivedInventory(arrival, () => bpSaveBags(next), lots);
            }
        } catch (error) {
            errorText.textContent = error.message;
            return;
        }
        dialog.close();
        await onSaved();
    });

    updateFields();
    dialog.append(form);
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    document.body.append(dialog);
    dialog.showModal();
}

async function openPurchasePlanForItem(id, scope, onSaved, initialTab = "purchase") {
    try {
        const result = await fetchCalculation();
        const item = result.items.find(option => option.id === id);
        if (!item) throw new Error("対象の用品を読み込めませんでした。");
        syncDetailsInventory(result);
        openProductPlanDialogV3(item, scope, onSaved, initialTab);
    } catch (error) {
        window.alert(error.message);
    }
}

function openProductPlanDialogV3(item, scope = "all", onSaved, initialTab = "purchase") {

    const existing = byId("product-plan-dialog");

    if (existing) {

        if (existing.open) {
            existing.close();
        }

        existing.remove();
    }

    let counts = getPurchasePlanCountsV3(item);

    const dialog = createElement(
        "dialog",
        "product-plan-dialog"
    );

    dialog.id = "product-plan-dialog";
    dialog.setAttribute("aria-labelledby", "product-plan-title");

    const layout = createElement(
        "div",
        "product-plan-layout"
    );

    const header = createElement(
        "div",
        "product-plan-header"
    );

    const closeButton = createElement(
        "button",
        "dialog-close",
        "×"
    );

    closeButton.type = "button";

    closeButton.setAttribute(
        "aria-label",
        "閉じる"
    );

    closeButton.addEventListener(
        "click",
        () => dialog.close()
    );

    const title = createElement("h2", "", item.name);
    const priority = { essential: "必須", recommended: "推奨", optional: "任意" }[
        scope === "go" ? item.go_priority : item.home_priority || item.go_priority];
    if (priority) title.append(createElement("span", "item-detail-priority", priority));
    title.id = "product-plan-title";
    header.append(title, closeButton);

    const overview = createElement("div", "item-detail-overview");
    const image = dashboardSupplyImage(item, false);
    const coverage = createElement("div");
    overview.append(image, coverage);
    const tabs = createElement("div", "dashboard-filters item-detail-tabs");
    tabs.setAttribute("role", "group");
    tabs.setAttribute("aria-label", "用品詳細の操作");
    const ownedTab = createElement("button", "", "所有品の登録・管理");
    const purchaseTab = createElement("button", "", "購入する商品を探す");
    ownedTab.type = purchaseTab.type = "button";
    tabs.append(ownedTab, purchaseTab);
    const ownedPanel = createElement("div", "product-plan-body");
    const ownedContents = createElement("div");
    const targets = createElement("div", "product-plan-tools");
    const target = createElement("select");
    target.setAttribute("aria-label", "登録先");
    let activeTarget = scope === "go"
        ? bpBags.find(bag => bag.id === bpSelectedBag && !bag.isPreview)?.id || bpBags.find(bag => !bag.isPreview)?.id || ""
        : "home";

    function renderOwned() {
        const registered = bpBags.filter(bag => !bag.isPreview);
        target.replaceChildren(new Option("自宅備蓄", "home"),
            ...registered.map(bag => new Option(bag.name, bag.id)));
        if (!activeTarget && registered.some(bag => bag.id === bpSelectedBag)) activeTarget = bpSelectedBag;
        if (!activeTarget) target.prepend(new Option("登録先を選択", ""));
        target.value = activeTarget;
        ownedContents.replaceChildren();
        addBag.hidden = activeTarget === "home";
        if (activeTarget === "home") {
            stockMigrate(stockCatalog.filter(row => row.id === item.id));
            stockRenderManagement({ ...item, unit: item.home_unit || item.unit }, ownedContents);
        } else if (registered.some(bag => bag.id === activeTarget)) {
            bpSelectedBag = activeTarget;
            bpRenderItemManagement(ownedContents, { ...item, unit: item.go_unit || item.unit });
        } else {
            ownedContents.append(createElement("p", "muted", "収納先のリュックを登録してください。"));
        }
    }
    target.addEventListener("change", () => {
        activeTarget = target.value;
        renderOwned();
    });
    const addBag = createElement("button", "button button-outline", "＋ リュック追加");
    addBag.type = "button";
    addBag.addEventListener("click", () => bpOpenBagDialog("add"));
    targets.append(target, addBag);
    const ownedQuantities = createElement("div", "purchase-inventory-scopes");
    overview.append(ownedQuantities);
    ownedPanel.append(targets, ownedContents);

    const body = createElement(
        "div",
        "product-plan-body"
    );

    const context = createElement("div", "product-plan-context");
    if (item.recommended_food) {
        context.appendChild(createElement("div", "", "サービス独自の推奨数量"));
    }
    const tools = createElement(
        "div",
        "product-plan-tools"
    );

    const clearButton = createElement(

        "button",

        "button button-outline",

        "すべてクリア"
    );

    clearButton.type = "button";

    tools.appendChild(clearButton);

    const optionsContainer = createElement("div", "product-plan-options");
    let batteryFilter;
    if (item.battery_rows?.home) {
        const names = [...new Set(item.product_options.map(product => product.battery_spec).filter(Boolean))];
        batteryFilter = createElement("select");
        batteryFilter.setAttribute("aria-label", "乾電池の規格");
        batteryFilter.append(new Option("すべての電池規格", ""), ...names.map(name => new Option(name, name)));
        tools.append(batteryFilter);
        batteryFilter.addEventListener("change", updateAllOptions);
        for (const [key, label] of [["home", "在宅"], ["go", "持ち出し"]]) {
            for (const row of item.battery_rows[key] || []) {
                context.append(createElement("div", "", `${label} ${row.spec} 不足 ${row.shortage}本`));
            }
        }
    }
    const foodFilters = [...new Set(item.product_options.flatMap(product => product.food_types || []))];
    let foodFilter;
    if (foodFilters.length) {
        foodFilter = createElement("select");
        foodFilter.setAttribute("aria-label", "食品の種類");
        foodFilter.append(new Option("すべての食品", ""), ...foodFilters.map(name => new Option(name, name)));
        tools.appendChild(foodFilter);
        foodFilter.addEventListener("change", updateAllOptions);
    }

    const summaryContainer = createElement(
        "div",
        "product-plan-summary"
    );

    const errorText = createElement("p", "error");
    errorText.setAttribute("role", "alert");

    if (context.childElementCount) body.append(context);
    body.append(
        tools,

        optionsContainer,

        errorText
    );

    layout.append(

        header,
        overview,
        tabs,
        ownedPanel,
        body,

        summaryContainer
    );

    dialog.appendChild(layout);


    // ====================================
    // 商品カードの状態
    // ====================================

    const optionViews = new Map();

    function updateSummary() {
        clearButton.disabled = !item.product_options.some(product => counts[product.id] > 0);

        const summary = calculatePurchasePlanV3(
            item,
            counts
        );

        renderPlanSummaryV3(summaryContainer, item, summary);
        renderPurchaseCoverage(coverage, item, summary);
        ownedQuantities.replaceChildren(...[["home", "自宅備蓄"], ["go", "非常持ち出し"]].map(([key, label]) => {
            const unit = item[`${key}_unit`] || item.unit;
            return createElement("div", "",
                `${label} · 所有 ${format(item[`${key}_owned`])}${unit} ／ 必要 ${format(item[`${key}_required`])}${unit}`);
        }));

    }


    function updateOption(product) {

        const view = optionViews.get(product.id);

        if (!view) return;

        const count = normalizePlanCountV3(
            counts[product.id]
        );

        view.card.classList.toggle(
            "selected",
            count > 0
        );

        view.input.value = count;
        view.input.max = product.selectable ? "99999" : count;
        view.card.hidden = (!product.selectable && count === 0)
            || Boolean(batteryFilter?.value && product.battery_spec !== batteryFilter.value)
            || Boolean(foodFilter?.value && !product.food_types?.includes(foodFilter.value));

        view.minus.disabled = count <= 0;

        view.plus.disabled = !product.selectable || count >= 99999;

        view.counterRow.hidden = count === 0;
        view.add.hidden = count > 0 || !product.selectable;
        view.status.textContent = product.inactive ? "購入候補から除外済み" : count > 0 ? "購入リストに追加済み" : "未追加";

        view.quantity.textContent =

            `購入予定：` +

            `${format(
                count * product.quantity_per_package
            )}${item.unit}`;

        view.price.textContent = yen(

            product.price == null

                ? null

                : count * product.price
        );
    }


    function updateAllOptions() {

        (item.product_options || []).forEach(
            updateOption
        );

        updateSummary();
    }


    async function persistCounts(changes) {
        try {
            counts = updatePurchaseCounts(item, changes);
            errorText.textContent = "";
            updateAllOptions();
            await onSaved?.();
        } catch (error) {
            updateAllOptions();
            errorText.textContent = "購入リストを更新できませんでした。";
        }
    }

    function changeCount(product, value) {
        const requested = normalizePlanCountV3(value);
        const count = product.selectable ? requested : Math.min(requested, normalizePlanCountV3(counts[product.id]));
        return persistCounts({ [product.id]: count });
    }

    // ====================================
    // 商品候補カード
    // ====================================

    function createOptionCard(product) {

        const card = createElement(
            "div",
            "plan-option-card"
        );

        const heading = createElement(
            "div",
            "plan-option-heading"
        );

        const info = createElement(
            "div",
            "plan-option-info"
        );

        const titleRow = createElement("div", "plan-option-title-row");
        titleRow.append(
            createElement("div", "plan-option-name", product.name),
            createElement("div", "plan-option-price", yen(product.price))
        );
        const specRow = createElement("div", "plan-option-spec-row");
        specRow.append(
            createElement("div", "plan-option-description", product.food_components && !product.quantity_per_package
                ? "旧記録・内訳未確認" : `内容量：${format(product.quantity_per_package)}${item.unit}`),
            ...[product.brand, product.package_kind, product.battery_spec, ...(product.first_aid_parts || []), ...(product.food_details || []),
                ...Object.values(product.food_components || {}).map(row => `${row.item} ${format(row.quantity)}${row.item === "主食" ? "食" : "食分"}`),
                ...(product.specifications || [])].filter(Boolean).map(
                spec => createElement("div", "plan-option-description", spec)
            )
        );
        info.append(titleRow, specRow);

        heading.append(

            createPlanProductImageV3(
                item,
                product
            ),

            info
        );


        // 購入数コントロール

        const counterRow = createElement(
            "div",
            "plan-counter-row"
        );

        const counter = createElement(
            "div",
            "plan-counter"
        );

        const minus = createElement(
            "button",
            "plan-counter-button",
            "−"
        );

        minus.type = "button";

        minus.setAttribute(
            "aria-label",
            `${product.name}の購入数を減らす`
        );

        const input = createElement(
            "input",
            "plan-counter-value"
        );

        input.type = "number";
        input.min = "0";
        input.max = "99999";
        input.step = "1";

        input.setAttribute(
            "aria-label",
            `${product.name}の購入数`
        );

        const plus = createElement(
            "button",
            "plan-counter-button",
            "+"
        );

        plus.type = "button";

        plus.setAttribute(
            "aria-label",
            `${product.name}の購入数を増やす`
        );

        minus.addEventListener(
            "click",
            () => {

                changeCount(

                    product,

                    normalizePlanCountV3(
                        counts[product.id]
                    ) - 1
                );
            }
        );

        plus.addEventListener(
            "click",
            () => {

                changeCount(

                    product,

                    normalizePlanCountV3(
                        counts[product.id]
                    ) + 1
                );
            }
        );

        input.addEventListener(
            "change",
            () => {

                changeCount(
                    product,
                    input.value
                );
            }
        );

        counter.append(

            minus,

            input,

            plus
        );

        counterRow.append(

            createElement(
                "span",
                "muted",
                "購入数"
            ),

            counter
        );


        // 商品ごとの購入数量と小計

        const subtotal = createElement(
            "div",
            "plan-option-subtotal"
        );

        const quantity = createElement(
            "span",
            "muted"
        );

        const price = createElement(
            "strong"
        );

        subtotal.append(

            quantity,

            price
        );

        counterRow.append(subtotal);
        const actions = createElement("div", "product-plan-tools");
        const add = createElement("button", "button button-outline", "購入リストに追加");
        add.type = "button";
        add.addEventListener("click", () => changeCount(product, 1));
        const status = createElement("span", "muted");
        status.setAttribute("aria-live", "polite");
        const external = product.is_sample ? null : createProductStoreLink(product.url);
        if (external) actions.append(external);
        actions.append(add, status);
        card.append(heading, counterRow, actions);

        optionViews.set(

            product.id,

            {
                card,
                input,
                minus,
                plus,
                counterRow,
                add,
                status,
                quantity,
                price
            }
        );

        updateOption(product);

        return card;
    }


    // ====================================
    // 商品候補を描画
    // ====================================

    (item.product_options || []).forEach(product => {

        if (!product.selectable && !normalizePlanCountV3(counts[product.id])) return;
        optionsContainer.appendChild(

            createOptionCard(product)
        );
    });


    // ====================================
    // すべてクリア
    // ====================================

    if (!optionsContainer.childElementCount) {
        optionsContainer.append(createElement("p", "muted", "購入候補の商品は未登録です。"));
    }
    clearButton.addEventListener("click", () =>
        persistCounts(Object.fromEntries(item.product_options.map(product => [product.id, 0]))));

    dialog.addEventListener(
        "close",
        () => dialog.remove(),
        { once: true }
    );

    function switchTab(tab) {
        const owned = tab === "owned";
        ownedTab.setAttribute("aria-pressed", String(owned));
        purchaseTab.setAttribute("aria-pressed", String(!owned));
        ownedPanel.hidden = !owned;
        body.hidden = summaryContainer.hidden = owned;
        if (owned) renderOwned();
    }
    ownedTab.addEventListener("click", () => switchTab("owned"));
    purchaseTab.addEventListener("click", () => switchTab("purchase"));
    dialog.refreshInventory = updated => {
        item = updated;
        counts = getPurchasePlanCountsV3(item);
        updateAllOptions();
        if (!ownedPanel.hidden) renderOwned();
    };
    dialog.dataset.itemId = item.id;
    dialog.onInventoryChanged = onSaved;
    switchTab(initialTab);

    document.body.appendChild(dialog);

    updateSummary();

    dialog.showModal();
}

// ========================================
// 購入リスト v3
// ========================================

async function initShopping() {
    const params = new URLSearchParams(location.search);
    const scope = byId("shopping-scope");
    const view = byId("shopping-view");
    const category = byId("shopping-category");
    const sort = byId("shopping-sort");
    scope.value = ["home", "go"].includes(params.get("storage")) ? params.get("storage") : "all";
    view.value = params.get("missing") === "1" ? "short" : params.get("view") === "all" ? "all" : "shopping";
    sort.value = params.get("sort") === "priority" ? "priority" : "category";
    const target = params.get("item");

    let renderVersion = 0;
    async function render(focusId, loadedResult) {
        const version = ++renderVersion;
        try {
            const result = loadedResult ?? await fetchCalculation(sort.value);
            if (version !== renderVersion) return;
            syncDetailsInventory(result);
            const plans = result.items.map(item => item.purchase_plan);
            renderPrice("shopping", {
                known_total_price: plans.reduce((sum, plan) => sum + plan.knownTotal, 0),
                has_unpriced_items: plans.some(plan => plan.hasUnknownPrice),
                has_sample_products: plans.some(plan => plan.hasSample)
            });
            showError("");
            const selectedCategory = category.value;
            const categories = [...new Set(result.items.filter(item => item.quantity > 0 || item.purchase_plan.products.length).map(item => item.category))];
            category.replaceChildren(new Option("すべてのカテゴリ", "all"),
                ...categories.map(name => new Option(name, name)));
            category.value = categories.includes(selectedCategory) ? selectedCategory : "all";
            const rows = result.items.filter(item => {
                const required = scope.value === "all" ? item.quantity : item[`${scope.value}_required`];
                const shortage = scope.value === "all" ? item.shortage : item[`${scope.value}_shortage`];
                const planned = item.purchase_plan.products.length > 0;
                const matchesView = {
                    all: true,
                    shopping: shortage > 0 || planned,
                    selected: planned,
                    short: shortage > 0
                };
                return (required > 0 || planned) && (category.value === "all" || item.category === category.value) && matchesView[view.value];
            });
            const container = byId("shopping-items");
            if (view.value === "shopping") rows.sort((a, b) =>
                Number(b.purchase_plan.products.length > 0) - Number(a.purchase_plan.products.length > 0));
            container.replaceChildren(...rows.map(item => shoppingPlanCard(item, scope.value, () => render(item.id))));
            if (!rows.length) container.appendChild(createElement("p", "muted", "該当する用品はありません。"));
            if (focusId) byId(`shopping-item-${focusId}`)?.querySelector("button")?.focus();
        } catch (error) {
            showError(error.message);
        }
    }

    try {
        const result = await fetchCalculation(sort.value);
        for (const name of new Set(result.items.map(item => item.category))) category.add(new Option(name, name));
        if ([...category.options].some(option => option.value === params.get("category"))) {
            category.value = params.get("category");
        }
        for (const filter of [scope, view, category, sort]) filter.addEventListener("change", () => render());
        await render(undefined, result);
        byId(`shopping-item-${target}`)?.scrollIntoView({ block: "nearest" });
    } catch (error) {
        showError(error.message);
    }
}

function shoppingPlanCard(item, scope, onSaved) {
    const plan = item.purchase_plan;
    const card = createElement("article", "shopping-plan-card");
    card.id = `shopping-item-${item.id}`;
    const heading = createElement("div", "shopping-plan-heading");
    const title = createElement("h3");
    const details = createElement("button", "item-detail-title-button", item.name + (item.recommended_food ? "（推奨）" : ""));
    details.type = "button";
    details.addEventListener("click", () => openPurchasePlanForItem(item.id, scope, onSaved));
    title.append(details);
    heading.append(title);
    const edit = createPurchasePlanButton(item, scope, onSaved);
    if (edit) heading.appendChild(edit);
    card.appendChild(heading);

    if (plan.products.length && item.management?.home && !Object.values(item.management).some(entry => entry.managed)) {
        card.appendChild(createElement("p", "muted", "購入目標の集計対象外"));
    }
    const inventory = createElement("div", "purchase-inventory-scopes");
    for (const [key, label, path] of [["home", "自宅備蓄", "/stock"], ["go", "非常持ち出し", "/backpack"]]) {
        if (!item[`${key}_required`]) continue;
        const line = createElement("div", scope === key ? "purchase-current-scope" : "");
        const link = createElement("a", "", label);
        link.href = key === "home" ? `${path}?item=${item.id}` : path;
        line.append(link, document.createTextNode(
            ` · 所有 ${format(item[`${key}_owned`])} / ${format(item[`${key}_required`])}${item[`${key}_unit`] || item.unit}`));
        inventory.appendChild(line);
    }
    if (scope === "all") card.appendChild(inventory);
    const [required, owned, shortage] = scope === "all" ? [item.quantity, item.owned, item.shortage]
        : [item[`${scope}_required`], item[`${scope}_owned`], item[`${scope}_shortage`]];
    const unit = item[`${scope}_unit`] || item.unit;
    card.append(createElement("p", "shopping-plan-metrics", [
        ["必要", required, unit], ["所有", owned, unit], ["不足", shortage, unit], ["購入予定", plan.quantity, item.unit]
    ].map(([label, quantity, unit]) => `${label} ${format(quantity)}${unit}`).join(" · ")));
    if (!plan.products.length) {
        card.appendChild(createElement("p", "muted", item.product_options?.some(product => product.selectable) ? "商品未選択" : "購入候補の商品は未登録です。"));
        return card;
    }
    for (const product of plan.products) {
        if (product.shared_charge) continue;
        const row = createPlanProductRowV3(item, product);
        const controls = createElement("div", "shopping-product-controls");
        const actions = createElement("div", "product-plan-tools");
        const label = createElement("label", "", "購入数 ");
        const count = createElement("input");
        count.type = "number";
        count.min = "1";
        count.max = product.selectable ? "99999" : String(product.packages);
        count.step = "1";
        count.required = true;
        count.value = product.packages;
        label.append(count);
        const remove = createElement("button", "button button-outline", "削除");
        remove.type = "button";
        async function save(value) {
            try {
                updatePurchaseCounts(item, { [product.id]: value });
                await onSaved();
            } catch (error) {
                count.value = product.packages;
                showError(error.message);
            }
        }
        count.addEventListener("change", () => {
            if (count.reportValidity()) save(count.value);
            else count.value = product.packages;
        });
        remove.addEventListener("click", () => save(0));
        if (!product.is_sample) {
            const link = createProductStoreLink(product.url);
            if (link) actions.append(link);
            const receive = createElement("button", "button button-outline", "届いた商品を登録");
            receive.type = "button";
            receive.disabled = product.quantity_per_package <= 0;
            receive.addEventListener("click", () => openArrivalDialog(item, product, scope, onSaved));
            actions.append(receive);
        }
        controls.append(label, remove, actions);
        row.append(controls);
        card.append(row);
    }
    if (plan.products.some(product => product.shared_charge)) {
        card.append(createElement("p", "muted", "総合セットは主食の購入予定から変更できます。"));
    }
    return card;
}
