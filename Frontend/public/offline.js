// Shows the member's own QR card, kept by the app after they last opened it (lib/api.ts, keepCard).
try {
  const card = JSON.parse(localStorage.getItem("gymflow_card") || "null");
  if (card && typeof card.svg === "string") {
    // As an image, so nothing inside it can run.
    document.getElementById("qr").src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(card.svg);
    document.getElementById("name").textContent = card.name;
    document.getElementById("gym").textContent = card.gym;
    document.getElementById("card").style.display = "block";
    document.getElementById("plain").style.display = "none";
  }
} catch {
  // nothing kept: the plain message stays
}
