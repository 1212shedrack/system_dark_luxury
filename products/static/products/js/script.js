// Live client-side product search preserving flex card layout
(function () {
    const searchInput = document.getElementById("search");
    if (!searchInput) return;

    searchInput.addEventListener("input", function () {
        const value = this.value.trim().toLowerCase();
        const cards = document.querySelectorAll("#grid .card");

        cards.forEach(card => {
            const haystack = (card.dataset.searchText || card.innerText || "").toLowerCase();
            if (!value || haystack.includes(value)) {
                card.classList.remove("card-hidden");
            } else {
                card.classList.add("card-hidden");
            }
        });
    });
})();
