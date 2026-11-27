"use strict";

const byId = (id) => document.getElementById(id);
const chipFormat = new Intl.NumberFormat("lv-LV", { maximumFractionDigits: 1 });
const actionNames = { HIT: "Ņemt", STAND: "Stāties", DOUBLE: "Dubultot", SPLIT: "Dalīt" };
const shortcuts = { h: "HIT", s: "STAND", d: "DOUBLE", p: "SPLIT" };
const results = { win: "Uzvara", loss: "Zaudējums", push: "Neizšķirts", bust: "Virs 21", blackjack: "Blackjack" };
const suits = {
    H: ["♥", "ercena"],
    D: ["♦", "kārava"],
    C: ["♣", "kreica"],
    S: ["♠", "pīķa"],
};
const ranks = { A: "dūzis", K: "kungs", Q: "dāma", J: "kalps", T: "desmitnieks" };
const actionButtons = [...document.querySelectorAll("[data-action]")];
const presetButtons = [...document.querySelectorAll("[data-bet]")];
const betInput = byId("bet");

let state = null;
let pending = false;
let hint = null;

function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function renderCard(card, previous, animate) {
    const node = element("div", "card");
    if (card === undefined) {
        node.classList.add("placeholder");
        node.setAttribute("aria-hidden", "true");
        node.textContent = "◇";
        return node;
    }
    node.setAttribute("role", "img");
    if (animate && card !== previous) node.classList.add("new-card");
    if (card === null) {
        node.classList.add("face-down");
        node.setAttribute("aria-label", "Aizklāta kārts");
        node.textContent = "♠";
        return node;
    }
    const rank = card.slice(0, -1);
    const suit = card.slice(-1);
    const [symbol, name] = suits[suit];
    const display = rank === "T" ? "10" : rank;
    node.setAttribute("aria-label", name + " " + (ranks[rank] || display));
    node.classList.toggle("red", suit === "H" || suit === "D");
    for (const position of ["", " reversed"]) {
        const edge = element("span", "card-edge" + position, display);
        edge.setAttribute("aria-hidden", "true");
        edge.append(element("span", "", symbol));
        node.append(edge);
    }
    const center = element("span", "card-center", symbol);
    center.setAttribute("aria-hidden", "true");
    node.append(center);
    return node;
}

function renderCards(container, cards, previous, split = false) {
    const animate = cards.length !== previous.length || cards.some((card, i) => card !== previous[i]);
    const visibleCards = cards.length ? cards : [undefined, undefined];
    container.classList.toggle("is-packed", cards.length > (split ? 2 : 3));
    container.style.setProperty("--card-count", Math.max(2, cards.length));
    container.replaceChildren(...visibleCards.map((card, i) => renderCard(card, previous[i], animate)));
}

function renderHands(previous) {
    const dealer = byId("dealer-total");
    dealer.hidden = state.dealerTotal === null;
    dealer.textContent = state.dealerTotal;
    renderCards(byId("dealer-cards"), state.dealer, previous?.dealer || []);

    const split = state.hands.length > 1;
    const hands = state.hands.length ? state.hands : [{ cards: [] }];
    const frames = hands.map((hand, i) => {
        const frame = element("section", "hand-frame");
        frame.classList.toggle("is-active", state.active === i);
        const heading = element("div", "hand-heading");
        const label = element("h2", "", split ? "Roka " + (i + 1) : "Tava roka");
        label.id = "player-hand-" + i;
        frame.setAttribute("aria-labelledby", label.id);
        heading.append(label);
        if (hand.total !== undefined) {
            const total = element("span", "total", hand.total);
            total.setAttribute("aria-label", hand.total + " punkti");
            heading.append(total);
        }
        if (hand.result) {
            const result = element("span", "result", results[hand.result]);
            result.dataset.result = hand.result;
            heading.append(result);
        }
        const cards = element("div", "cards");
        renderCards(cards, hand.cards, previous?.hands[i]?.cards || [], split);
        frame.append(heading, cards);
        return frame;
    });
    const player = byId("player-hands");
    player.classList.toggle("is-split", split);
    player.replaceChildren(...frames);
}

function renderStatus() {
    let title = "Likmes laiks";
    let detail = "Izvēlies likmi, lai saņemtu kārtis.";
    if (state.phase === "playing") {
        title = state.hands.length > 1 ? "Tavs gājiens · " + (state.active + 1) + ". roka" : "Tavs gājiens";
        detail = "Izvēlies, kā spēlēt šo roku.";
    } else if (state.phase === "settled") {
        title = state.hands.length === 1 ? results[state.hands[0].result] : "Abas rokas izspēlētas";
        const outcome = state.delta === 0 ? "0" : (state.delta > 0 ? "+" : "−") + chipFormat.format(Math.abs(state.delta));
        detail = state.balance < 10 ? "Lai turpinātu, sāc jaunu spēli." : "Raunda bilance " + outcome + " žetoni";
    }
    byId("status-title").textContent = title;
    byId("status-detail").textContent = detail;
}

function maxBet() {
    return Math.min(200, Math.floor(state?.balance ?? 0));
}

function renderControls() {
    const playing = state?.phase === "playing";
    const cap = maxBet();
    const editable = !!state && !playing && cap >= 10;
    const stake = betInput.valueAsNumber;
    const locked = pending || !editable;
    betInput.disabled = !editable;
    betInput.max = Math.max(10, cap);
    byId("bet-heading").textContent = playing ? "Raunda sākuma likme" : "Tava likme";
    byId("bet-range").textContent = playing ? "Žetoni" : cap >= 10 ? "10–" + cap : "Min. 10";
    for (const button of presetButtons) {
        const value = Number(button.dataset.bet);
        button.disabled = locked || value > cap;
        button.setAttribute("aria-pressed", value === stake);
    }
    byId("bet-less").disabled = locked || stake <= 10;
    byId("bet-more").disabled = locked || stake >= cap;
    const deal = byId("deal");
    deal.disabled = locked || !Number.isInteger(stake) || stake < 10 || stake > cap;
    deal.firstChild.textContent = playing ? "Raunds notiek " : state?.phase === "settled" ? "Nākamais raunds " : "Dalīt kārtis ";
    byId("hint").disabled = pending || !(playing || editable);
    byId("reset-open").disabled = !state || pending;
    for (const button of actionButtons) {
        button.disabled = pending || !state?.legal.includes(button.dataset.action);
        button.classList.toggle("is-hint", hint?.action === button.dataset.action);
    }
}

function renderHint() {
    const target = byId("hint-text");
    target.classList.toggle("has-hint", !!hint);
    if (hint?.action) {
        target.textContent = "Bota gājiens · " + actionNames[hint.action];
    } else if (hint?.bet) {
        target.textContent = "Bota likme · " + chipFormat.format(hint.bet) + " žetoni";
    } else {
        target.textContent = state?.phase === "playing" ? "Uzzini, kuru gājienu izvēlētos bots." : "Uzzini, cik žetonu liktu bots.";
    }
}

function update(next) {
    const previous = state;
    if (previous?.revision === next.revision) return;
    state = next;
    hint = null;
    if (!next.round) betInput.value = 10;
    if (next.phase === "playing") betInput.value = next.stake;
    if (next.phase === "settled" && maxBet() >= 10) {
        betInput.value = Math.min(maxBet(), Number(betInput.value) || 10);
    }
    byId("round-number").textContent = String(Math.max(1, next.round)).padStart(2, "0");
    byId("balance").textContent = chipFormat.format(next.balance);
    byId("shoe-count").textContent = next.cardsRemaining + " / 208";
    byId("shoe-fill").style.width = 100 * next.cardsRemaining / 208 + "%";
    renderHands(previous);
    renderStatus();
    renderHint();
}

function showError(text) {
    const node = byId("error");
    node.hidden = !text;
    node.textContent = text || "";
}

async function request(operation, data = {}) {
    if (pending) return;
    const focus = document.activeElement;
    pending = true;
    showError("");
    renderControls();
    try {
        const options = operation ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...data, operation, revision: state.revision }),
        } : {};
        const response = await fetch("/api/table", options);
        const body = await response.json();
        if (body.state) update(body.state);
        if (!response.ok) {
            showError(body.error);
        } else if (body.hint) {
            hint = body.hint;
            renderHint();
        }
    } catch {
        showError("Savienojums ar galdu pārtrūka. Mēģini vēlreiz vai pārlādē lapu.");
    } finally {
        pending = false;
        renderControls();
        if (operation && document.activeElement === document.body) {
            if (focus instanceof HTMLButtonElement && !focus.disabled) {
                focus.focus({ preventScroll: true });
            } else if (state?.phase === "playing") {
                actionButtons.find((button) => !button.disabled)?.focus({ preventScroll: true });
            } else if (!byId("deal").disabled) {
                byId("deal").focus({ preventScroll: true });
            } else {
                byId("reset-open").focus({ preventScroll: true });
            }
        }
    }
}

function changeBet(value) {
    betInput.value = Math.max(10, Math.min(value, maxBet()));
    renderControls();
}

for (const button of presetButtons) {
    button.addEventListener("click", () => changeBet(Number(button.dataset.bet)));
}
for (const button of actionButtons) {
    button.addEventListener("click", () => request("act", { action: button.dataset.action }));
}
byId("bet-less").addEventListener("click", () => changeBet((betInput.valueAsNumber || 10) - 5));
byId("bet-more").addEventListener("click", () => changeBet((betInput.valueAsNumber || 10) + 5));
betInput.addEventListener("input", renderControls);
betInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !byId("deal").disabled) byId("deal").click();
});
byId("deal").addEventListener("click", () => request("deal", { bet: betInput.valueAsNumber }));
byId("hint").addEventListener("click", () => request("hint"));

const rules = byId("rules-dialog");
byId("rules-open").addEventListener("click", () => rules.showModal());
const reset = byId("reset-dialog");
byId("reset-open").addEventListener("click", () => {
    reset.returnValue = "";
    reset.showModal();
});
reset.addEventListener("close", () => {
    if (reset.returnValue === "reset") request("reset");
});

document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.repeat ||
        event.target instanceof HTMLInputElement || rules.open || reset.open || pending) return;
    const action = shortcuts[event.key.toLowerCase()];
    if (state?.legal.includes(action)) {
        event.preventDefault();
        request("act", { action });
    }
});

renderCards(byId("dealer-cards"), [], []);
request();
