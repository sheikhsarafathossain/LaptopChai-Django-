/**
 * LaptopChai Corporate UI Interactivity
 * 3D Physics tilt, interactive search pills, keyboard shortcuts, and performance benchmarks.
 */

document.addEventListener("DOMContentLoaded", () => {
    // 1. Initialize 3D Motion Card Tilt Effect
    init3DTilt();

    // 2. Initialize Sample Query Pills
    initQueryPills();

    // 3. Global Keyboard Shortcuts
    initKeyboardShortcuts();
});

/**
 * Enhanced 3D Physics card tilt effect for product cards
 */
function init3DTilt() {
    const cards = document.querySelectorAll(".card");
    if (!cards.length) return;

    cards.forEach((card) => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;

            // Gentle perspective angle calculation (-8 to +8 deg)
            const rotateX = ((y - centerY) / centerY) * -8;
            const rotateY = ((x - centerX) / centerX) * 8;

            card.style.transform = `perspective(1000px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) translateY(-4px) scale3d(1.02, 1.02, 1.02)`;
            card.style.zIndex = "10";
        });

        card.addEventListener("mouseleave", () => {
            card.style.transform = "perspective(1000px) rotateX(0deg) rotateY(0deg) translateY(0) scale3d(1, 1, 1)";
            card.style.zIndex = "1";
        });
    });
}

/**
 * Click handler for interactive sample query pills
 */
function initQueryPills() {
    const pills = document.querySelectorAll(".query-pill");
    const searchInput = document.querySelector(".search-input");
    const searchForm = document.querySelector(".search-container form, form.search-box-form");

    if (!pills.length || !searchInput) return;

    pills.forEach((pill) => {
        pill.addEventListener("click", () => {
            const queryText = pill.getAttribute("data-query") || pill.textContent.trim();
            searchInput.value = queryText;
            searchInput.focus();

            // Visual feedback pulse
            pill.style.transform = "scale(0.95)";
            setTimeout(() => {
                pill.style.transform = "";
            }, 150);

            // If user double-clicks or prefers instant submission
            if (searchForm && pill.hasAttribute("data-autosubmit")) {
                searchForm.submit();
            }
        });
    });
}

/**
 * Keyboard shortcuts ('/' to focus search)
 */
function initKeyboardShortcuts() {
    document.addEventListener("keydown", (e) => {
        if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
            const searchInput = document.querySelector(".search-input");
            if (searchInput) {
                e.preventDefault();
                searchInput.focus();
                searchInput.select();
            }
        }
    });
}

