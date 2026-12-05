"use strict";

const EXPIRY_PERIOD_OPTIONS = [3, 6, 12, 24, 36, 60, 84, 120, 180, 240, 300];

function expiryMonthsLabel(months) {
    const years = Math.floor(months / 12);
    const rest = months % 12;
    return `${years ? `${years}年` : ""}${rest ? `${rest}か月` : ""}`;
}

function expiryMonthIndex(value) {
    const [year, month] = value.slice(0, 7).split("-").map(Number);
    return year * 12 + month - 1;
}

function expiryMonthAfter(value, months) {
    const index = expiryMonthIndex(value) + months;
    return `${Math.floor(index / 12)}-${String(index % 12 + 1).padStart(2, "0")}`;
}

function expiryMonthEnd(value) {
    const [year, month] = value.split("-").map(Number);
    return `${value}-${new Date(Date.UTC(year, month, 0)).getUTCDate()}`;
}

function lotExpiryText(lot) {
    if (lot.expiryPrecision !== "month") return lot.expiry;
    return `${lot.expiry.slice(0, 7).replace("-", "/")}${lot.expiryEstimated ? "（推定）" : ""}`;
}

function expiryProductDefault(item, product) {
    if (product?.shelf_life_months) return product.shelf_life_months;
    if (product?.shelf_life_status) return product.shelf_life_status === "not_required" ? "none" : "unknown";
    return item?.expiry_tracking === false ? "none" : "unknown";
}

function setExpiryProductSuggestions(list, item) {
    const names = new Set((item?.product_options || [])
        .filter(product => product.asin && Object.keys(product.food_components || {}).length <= 1)
        .map(product => product.name));
    list.replaceChildren(...[...names].map(name => new Option(name)));
}

function createExpiryFields(container, lot, item, product, purchaseInput) {
    const today = stockToday().slice(0, 7);
    let initialBase = lot?.expiryBaseMonth || purchaseInput?.value.slice(0, 7) || today;
    const previousExpiry = lot?.expiry || "";
    let directMonth = previousExpiry.slice(0, 7) || today;
    let periodChanged = false;
    const originalMode = lot?.expiryMode === "date"
        ? (lot.expiryEstimated && lot.shelfLifeMonths ? lot.shelfLifeMonths : "direct")
        : lot?.expiryMode === "none" ? "none" : "unknown";
    const period = createElement("select");
    period.setAttribute("aria-label", "保存期間");
    const result = createElement("output");
    result.setAttribute("aria-live", "polite");
    const note = createElement("p", "expiry-field-note muted");

    function monthSelects(label, value) {
        const group = createElement("span", "expiry-month-selects");
        const year = createElement("select");
        const month = createElement("select");
        year.setAttribute("aria-label", `${label}の年`);
        month.setAttribute("aria-label", `${label}の月`);
        const current = Number(today.slice(0, 4));
        const first = Math.min(current - 50, Number(value.slice(0, 4)));
        for (let number = first; number <= Math.max(current + 50, Number(value.slice(0, 4))); number++) {
            year.add(new Option(`${number}年`, number));
        }
        for (let number = 1; number <= 12; number++) {
            const padded = String(number).padStart(2, "0");
            month.add(new Option(`${number}月`, padded));
        }
        const set = value => {
            const [selectedYear, selectedMonth] = value.split("-");
            if (![...year.options].some(option => option.value === selectedYear)) {
                year.add(new Option(`${selectedYear}年`, selectedYear));
            }
            year.value = selectedYear;
            month.value = selectedMonth;
        };
        set(value);
        group.append(year, month);
        return { group, set, value: () => `${year.value}-${month.value}` };
    }

    const base = monthSelects("基準年月", initialBase);
    const direct = monthSelects("期限年月", directMonth);
    const baseRow = createElement("div", "expiry-field-row");
    baseRow.append(createElement("span", "", "基準年月"), base.group);
    const periodRow = createElement("div", "expiry-field-row");
    periodRow.append(createElement("span", "", "保存期間"), period);
    const deadlineRow = createElement("div", "expiry-field-row");
    const deadline = createElement("span", "expiry-field-value");
    deadline.append(result, direct.group);
    deadlineRow.append(createElement("span", "", "期限年月"), deadline);
    container.classList.add("expiry-fields");
    container.replaceChildren(baseRow, periodRow, deadlineRow, note);

    function setPeriods(mode, product) {
        const months = [...new Set([...EXPIRY_PERIOD_OPTIONS, Number(mode), Number(product?.shelf_life_months)])]
            .filter(value => Number.isInteger(value) && value > 0).sort((a, b) => a - b);
        period.replaceChildren(new Option("期限未確認", "unknown"), new Option("期限なし", "none"),
            new Option("期限を直接指定", "direct"), ...months.map(months => new Option(expiryMonthsLabel(months), months)));
        period.value = String(mode);
        update();
    }

    function update() {
        const months = Number(period.value);
        const isDirect = period.value === "direct";
        if (months) directMonth = expiryMonthAfter(base.value(), months);
        direct.group.hidden = !isDirect;
        result.hidden = isDirect;
        result.textContent = months ? `${directMonth.replace("-", "/")}（推定）` : "—";
        const hasExactDate = isDirect && direct.value() === previousExpiry.slice(0, 7) && lot?.expiryPrecision !== "month";
        note.textContent = months ? "購入年月などを基準にした推定です。実際の期限は商品に記載された表示を確認してください。"
            : hasExactDate ? `登録済みの期限日：${previousExpiry}` : "";
        note.hidden = !note.textContent;
    }

    base.group.addEventListener("change", update);
    direct.group.addEventListener("change", () => { directMonth = direct.value(); update(); });
    period.addEventListener("change", () => {
        periodChanged = true;
        if (period.value === "direct") direct.set(directMonth);
        update();
    });
    setPeriods(lot ? originalMode : expiryProductDefault(item, product), product);
    return {
        suggest(item, product) {
            if (!lot && !periodChanged) setPeriods(expiryProductDefault(item, product), product);
        },
        syncPurchase() {
            if (!lot && base.value() === initialBase) {
                initialBase = purchaseInput?.value.slice(0, 7) || today;
                base.set(initialBase);
                update();
            }
        },
        value() {
            const months = Number(period.value) || null;
            const isDirect = period.value === "direct";
            const month = months ? expiryMonthAfter(base.value(), months) : isDirect ? direct.value() : "";
            const preserveDay = isDirect && month === previousExpiry.slice(0, 7) && lot?.expiryPrecision !== "month";
            return {
                expiryMode: month ? "date" : period.value,
                expiry: month ? preserveDay ? previousExpiry : expiryMonthEnd(month) : "",
                expiryPrecision: month ? preserveDay ? "day" : "month" : null,
                expiryEstimated: Boolean(months),
                expiryBaseMonth: base.value(),
                shelfLifeMonths: months
            };
        }
    };
}
