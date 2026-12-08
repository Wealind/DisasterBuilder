"use strict";

const EXPIRY_SORT_KEY = "disaster_builder_expiry_sort";
const EXPIRY_DAY = 86400000;
const EXPIRY_LABELS = {
    expired: "期限切れ",
    soon: "期限間近",
    valid: "期限に余裕あり",
    unknown: "期限未確認"
};

function expiryDay(value) {
    return value ? Date.parse(`${value}T00:00:00Z`) / EXPIRY_DAY : NaN;
}

function expiryRange(rows, today, period) {
    if (period !== "all") {
        const months = Number(period) * 12;
        const date = new Date(today * EXPIRY_DAY);
        const monthStart = offset => Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + offset, 1) / EXPIRY_DAY;
        const start = monthStart(-months / 4);
        return [start, monthStart(months * 3 / 4)];
    }

    let start = today;
    let end = today;
    for (const row of rows) {
        start = Math.min(start, row.expiry, Number.isFinite(row.purchased) ? row.purchased : today);
        end = Math.max(end, row.expiry);
    }
    const padding = Math.max(3, Math.ceil((end - start) * 0.025));
    return [start - padding, Math.max(end + padding, start + 27)];
}

function expiryRecords() {
    const catalog = new Map(stockCatalog.map(item => [String(item.id), item]));
    const sources = [
        { key: "home", name: "自宅備蓄", lots: stockData.lots, status: stockLotStatus },
        ...bpBags.map(bag => ({ key: bag.id, name: bag.name, lots: bag.lots || [], status: bpLotStatus }))
    ];
    const rows = [];
    for (const [locationOrder, source] of sources.entries()) {
        for (const lot of source.lots) {
            const item = catalog.get(String(lot.itemId));
            if (!item || lot.expiryMode === "none" || !(Number(lot.quantity) > 0)) continue;
            const expiry = lot.expiryMode === "date" ? expiryDay(lot.expiry) : NaN;
            const home = locationOrder === 0;
            rows.push({
                lot, item, expiry, purchased: expiryDay(lot.purchased),
                status: Number.isFinite(expiry) ? source.status(lot) : "unknown",
                name: lot.name || item.name, location: source.name, locationKey: source.key,
                locationOrder, home, unit: (home ? item.home_unit : item.go_unit) || item.unit
            });
        }
    }
    return rows;
}

function expiryImage(row) {
    const url = safeUrl(row.lot.imageUrl || row.item.product_options?.find(product =>
        String(product.id) === String(row.lot.productId))?.image_url);
    if (!url) return supplyImage(row.item);
    const frame = createElement("div", "supply-image");
    const img = createElement("img");
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("error", () => frame.replaceWith(supplyImage(row.item)), { once: true });
    img.src = url;
    frame.append(img);
    return frame;
}

function expiryTimeline(row, position, today) {
    const timeline = createElement("span", "expiry-track");
    const end = position(row.expiry);
    const knownPurchase = Number.isFinite(row.purchased) && row.purchased <= row.expiry;
    const start = knownPurchase ? position(row.purchased) : row.expiry >= today ? position(today) : end;
    const bar = createElement("span", `expiry-bar is-${row.status}`);
    bar.classList.toggle("is-dotted", !knownPurchase && row.expiry >= today && end > start);
    bar.classList.toggle("is-point", end === start);
    bar.style.left = `${start}%`;
    bar.style.width = `${end - start}%`;
    const marker = createElement("span", "expiry-today");
    marker.style.left = `${position(today)}%`;
    timeline.title = `購入日 ${knownPurchase ? row.lot.purchased : "不明"} ／ 期限 ${row.lot.expiry}`;
    timeline.append(bar, marker);
    return timeline;
}

function expiryYearTicks(start, end, width) {
    const firstYear = new Date(start * EXPIRY_DAY).getUTCFullYear();
    const lastYear = new Date(end * EXPIRY_DAY).getUTCFullYear();
    const years = (end - start) / 365.25;
    const minimumStep = Math.max(1, years * 56 / Math.max(1, width));
    const magnitude = 10 ** Math.floor(Math.log10(minimumStep));
    const step = [1, 2, 5, 10].map(value => value * magnitude).find(value => value >= minimumStep);
    const yearsInView = [];
    for (let year = Math.ceil(firstYear / step) * step; year <= lastYear; year += step) {
        const day = Date.UTC(year, 0, 1) / EXPIRY_DAY;
        if (day >= start && day <= end) yearsInView.push({ day, year });
    }
    // A narrow viewport can fall between two major ticks.
    if (!yearsInView.length && firstYear < lastYear) {
        yearsInView.push({ day: Date.UTC(lastYear, 0, 1) / EXPIRY_DAY, year: lastYear });
    }
    return yearsInView;
}

function expiryAxis(start, end, today, position) {
    const axis = byId("expiry-axis");
    const width = axis.clientWidth;
    const desktop = !window.matchMedia("(max-width: 768px)").matches;
    const years = desktop ? expiryYearTicks(start, end, width) : [];
    const grid = years.map(({ day }) =>
        `linear-gradient(var(--border), var(--border)) ${position(day)}% 0 / 1px 100% no-repeat`);
    axis.closest(".expiry-chart").style.setProperty("--expiry-year-grid",
        grid.join(", ") || "none");
    const labels = [];
    for (const { day, year } of years) {
        const label = createElement("span", "expiry-year-tick", `${year}年`);
        label.style.left = `clamp(18px, ${position(day)}%, calc(100% - 18px))`;
        labels.push(label);
    }
    for (const ratio of years.length ? [] : [0, 0.5, 1]) {
        const date = new Date(Math.round(start + (end - start) * ratio) * EXPIRY_DAY);
        const text = date.toISOString().slice(0, end - start > 90 ? 7 : 10).replaceAll("-", "/");
        const label = createElement("span", "expiry-tick", text);
        label.style.left = `${ratio * 100}%`;
        labels.push(label);
    }
    const marker = createElement("span", "expiry-today");
    marker.style.left = `${position(today)}%`;
    marker.setAttribute("aria-hidden", "true");
    axis.replaceChildren(...labels, marker);
}

function expirySortRows(rows, sort) {
    const dateOrder = date => Number.isFinite(date) ? date : Infinity;
    const compareExpiry = (a, b) => dateOrder(a.expiry) - dateOrder(b.expiry) || a.name.localeCompare(b.name, "ja");
    return rows.sort((a, b) => (
        sort === "category" ? a.item.category.localeCompare(b.item.category, "ja")
            : sort === "location" ? a.locationOrder - b.locationOrder
                : sort === "purchased" ? dateOrder(a.purchased) - dateOrder(b.purchased) : 0
    ) || compareExpiry(a, b));
}

function initExpiry() {
    const locationFilter = byId("expiry-location");
    const categoryFilter = byId("expiry-category");
    const statusFilter = byId("expiry-status");
    const period = byId("expiry-period");
    const details = byId("expiry-unknown");
    const sortButtons = [...document.querySelectorAll("[data-expiry-sort]")];
    let drawAxis;
    new ResizeObserver(() => drawAxis?.()).observe(byId("expiry-axis"));
    const saved = localStorage.getItem(EXPIRY_SORT_KEY);
    let sort = sortButtons.some(button => button.dataset.expirySort === saved) ? saved : "expiry";
    const initialStatus = new URLSearchParams(location.search).get("filter");
    if (Object.hasOwn(EXPIRY_LABELS, initialStatus)) statusFilter.value = initialStatus;
    details.open = statusFilter.value === "unknown";
    const filters = [locationFilter, categoryFilter, statusFilter, period];
    let previousFilter = filters.map(control => control.value);

    function trackFilterChange() {
        const nextFilter = filters.map(control => control.value);
        if (nextFilter.some((value, index) => value !== previousFilter[index])) {
            window.trackDisasterEvent?.("expiry_filtered");
        }
        previousFilter = nextFilter;
    }

    function openLot(row) {
        if (!row.home) bpSelectedBag = row.locationKey;
        openProductPlanDialogV3(row.item, row.home ? "home" : "go", render, "owned");
        const lot = byId("product-plan-dialog").querySelector(`[data-lot-id="${CSS.escape(String(row.lot.id))}"]`);
        if (lot) {
            lot.classList.add("expiry-focused-lot");
            lot.tabIndex = -1;
            lot.focus();
        }
    }

    function rowElement(row, position, today) {
        const line = createElement("button", "expiry-grid expiry-row");
        line.type = "button";
        const name = createElement("span", "expiry-name", row.name);
        name.title = row.name;
        const place = createElement("span", "expiry-location", row.location);
        if (row.home && row.lot.location) place.append(createElement("small", "", row.lot.location));
        line.append(expiryImage(row), name, createElement("span", "expiry-quantity", `${format(row.lot.quantity)}${row.unit}`), place);
        if (row.status === "unknown") {
            line.classList.add("expiry-unknown-row");
            line.append(createElement("span", "expiry-unknown-action", "期限を登録"));
        } else {
            const date = createElement("span", "expiry-date", row.lot.expiry.slice(0, 7).replace("-", "/"));
            date.title = row.lot.expiryPrecision === "month" ? date.textContent : row.lot.expiry;
            if (row.lot.expiryEstimated) date.append(createElement("small", "expiry-estimate", "推定"));
            const remaining = expiryMonthIndex(row.lot.expiry) - expiryMonthIndex(stockToday());
            const days = createElement("span", `expiry-days expiry-${row.status}`);
            days.title = EXPIRY_LABELS[row.status];
            days.append(createElement("strong", "", remaining < 0 ? `${expiryMonthsLabel(-remaining)}超過`
                : remaining === 0 ? "今月" : expiryMonthsLabel(remaining)));
            line.append(expiryTimeline(row, position, today), date, days);
        }
        line.addEventListener("click", () => openLot(row));
        return line;
    }

    function renderRows(container, rows, position, today) {
        const fragment = document.createDocumentFragment();
        let lastGroup;
        for (const row of expirySortRows(rows, sort)) {
            const grouped = sort === "category" ? [row.item.category, row.item.category]
                : sort === "location" ? [row.locationKey, row.location] : null;
            if (grouped && grouped[0] !== lastGroup) {
                lastGroup = grouped[0];
                fragment.append(createElement("h2", "expiry-group", grouped[1]));
            }
            fragment.append(rowElement(row, position, today));
        }
        container.replaceChildren(fragment);
    }

    function render() {
        const allRows = expiryRecords();
        const filtered = allRows.filter(row =>
            (!locationFilter.value || row.locationKey === locationFilter.value) &&
            (!categoryFilter.value || row.item.category === categoryFilter.value));
        const counts = { expired: 0, soon: 0, valid: 0, unknown: 0 };
        for (const row of filtered) counts[row.status]++;
        byId("expiry-counts").replaceChildren(...Object.entries(EXPIRY_LABELS).map(([key, label]) => {
            const button = createElement("button", `expiry-${key}`);
            button.type = "button";
            button.setAttribute("aria-pressed", String(statusFilter.value === key));
            button.append(createElement("span", "", label), createElement("strong", "", `${counts[key]}件`));
            button.addEventListener("click", () => {
                statusFilter.value = statusFilter.value === key ? "" : key;
                updateStatus();
                trackFilterChange();
                byId("expiry-counts").querySelector(`.expiry-${key}`).focus();
            });
            return button;
        }));
        sortButtons.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.expirySort === sort)));
        const visible = filtered.filter(row => !statusFilter.value || row.status === statusFilter.value);
        const dated = visible.filter(row => row.status !== "unknown");
        const unknown = visible.filter(row => row.status === "unknown");
        const today = expiryDay(stockToday());
        const [start, end] = expiryRange(dated, today, period.value);
        const position = day => Math.min(100, Math.max(0, (day - start) / (end - start) * 100));
        byId("expiry-heading").hidden = !dated.length;
        drawAxis = () => expiryAxis(start, end, today, position);
        drawAxis();
        const timeline = byId("expiry-rows");
        renderRows(timeline, dated, position, today);
        if (!dated.length) timeline.append(createElement("p", "expiry-empty",
            unknown.length ? "期限が登録された商品は表示条件に該当しません。" : "該当する商品はありません。"));
        details.hidden = !unknown.length;
        setText("expiry-unknown-title", `期限未確認（${unknown.length}件）`);
        renderRows(byId("expiry-unknown-rows"), unknown, position, today);
    }

    function updateStatus() {
        if (statusFilter.value === "unknown") details.open = true;
        render();
    }

    for (const control of filters) control.addEventListener("change", () => {
        if (control === statusFilter) updateStatus();
        else render();
        trackFilterChange();
    });
    for (const button of sortButtons) {
        button.addEventListener("click", () => {
            sort = button.dataset.expirySort;
            localStorage.setItem(EXPIRY_SORT_KEY, sort);
            render();
        });
    }
    fetchCalculation().then(result => {
        syncDetailsInventory(result);
        locationFilter.add(new Option("自宅備蓄", "home"));
        for (const bag of bpBags) locationFilter.add(new Option(bag.name, bag.id));
        for (const category of new Set(stockCatalog.map(item => item.category))) categoryFilter.add(new Option(category, category));
        render();
    }).catch(error => {
        showError(error.message);
        byId("expiry-rows").replaceChildren();
    });
}

document.addEventListener("DOMContentLoaded", initExpiry);
