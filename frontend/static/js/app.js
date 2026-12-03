/**
 * LaptopChai Storefront Interactivity
 */

document.addEventListener("DOMContentLoaded", () => {
    initMobileNav();
    initMobileFilterDrawer();
    initQueryPills();
    initQuickViewModal();
});

function initMobileNav() {
    const toggle = document.getElementById("mobileNavToggle");
    const links = document.getElementById("primaryNavLinks");
    if (!toggle || !links) return;
    toggle.addEventListener("click", () => {
        const isOpen = links.classList.toggle("open");
        toggle.setAttribute("aria-expanded", String(isOpen));
    });
}

function initMobileFilterDrawer() {
    const btn = document.getElementById("mobileFilterBtn");
    const sidebar = document.getElementById("catalogFilterSidebar");
    if (!btn || !sidebar) return;
    btn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
    });
}

function initQueryPills() {
    const pills = document.querySelectorAll(".query-pill");
    const searchInput = document.querySelector(".search-input");
    const searchForm = document.querySelector(".search-container form");
    if (!pills.length || !searchInput) return;

    pills.forEach((pill) => {
        pill.addEventListener("click", () => {
            const queryText = pill.getAttribute("data-query") || pill.textContent.trim();
            searchInput.value = queryText;
            if (searchForm) {
                searchForm.submit();
            } else {
                searchInput.focus();
            }
        });
    });
}

function getCardData(el) {
    const card = el.closest(".product-card");
    if (!card) return null;
    const d = card.dataset;
    return {
        company: d.company || "",
        product: d.productName || "",
        type_name: d.type || "",
        cpu: d.cpu || "",
        ram: d.ram || "",
        memory: d.memory || "",
        gpu: d.gpu || "",
        inches: d.inches || "",
        screen_resolution: d.screen || "",
        opsys: d.opsys || "",
        weight: d.weight || "",
        price_euros: Number(d.price || 0),
    };
}

function initQuickViewModal() {
    const modal = document.getElementById("quickViewModal");
    if (!modal) return;

    const titleEl = document.getElementById("qvTitle");
    const brandEl = document.getElementById("qvBrand");
    const priceEl = document.getElementById("qvPrice");
    const tableBody = document.getElementById("qvTableBody");
    const brandLink = document.getElementById("qvBrandLink");

    const closeModal = () => modal.classList.remove("open");

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") closeModal();
    });

    document.addEventListener("click", (e) => {
        const trigger = e.target.closest(".quick-view-btn");
        if (trigger) {
            const p = getCardData(trigger);
            if (!p) return;

            brandEl.textContent = `${p.company} · ${p.type_name}`;
            titleEl.textContent = p.product;
            priceEl.textContent = `€${p.price_euros.toFixed(0)}`;
            brandLink.href = `/products/?brand=${encodeURIComponent(p.company)}`;

            const rows = [
                ["Processor", p.cpu],
                ["Memory (RAM)", p.ram],
                ["Storage", p.memory],
                ["Graphics", p.gpu],
                ["Display", `${p.inches}" ${p.screen_resolution}`],
                ["Operating System", p.opsys || "—"],
                ["Weight", p.weight || "—"],
                ["Category", p.type_name],
            ];
            tableBody.innerHTML = rows
                .map(([label, val]) => `<tr><th>${escapeHtml(label)}</th><td>${escapeHtml(String(val))}</td></tr>`)
                .join("");

            modal.classList.add("open");
            return;
        }

        if (e.target.closest(".modal-close") || e.target === modal) {
            closeModal();
        }
    });
}

function escapeHtml(str) {
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}
