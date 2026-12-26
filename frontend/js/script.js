
"use strict";

// ======================================
// FINDORA - MAIN JAVASCRIPT
// ======================================

const API_URL = "http://127.0.0.1:5000";

// Toast notification and report navigation
function showMessage(message) {
    const text = String(message).toLowerCase();

    if (text.includes("reporting is coming next")) {
        const type = text.includes("found") ? "found" : "lost";
        window.location.href = `report.html?type=${type}`;
        return;
    }

    const toast = document.getElementById("toast");

    if (!toast) return;

    toast.textContent = message;
    toast.classList.add("show");

    clearTimeout(window.toastTimer);

    window.toastTimer = setTimeout(() => {
        toast.classList.remove("show");
    }, 3000);
}

// Backend connection test
async function checkBackend() {
    try {
        const response = await fetch(`${API_URL}/api/health`);

        if (!response.ok) {
            throw new Error("Backend unavailable");
        }

        const data = await response.json();

        console.log("FINDORA BACKEND:", data);

    } catch (error) {
        console.error("Backend connection failed:", error);
    }
}

// Start application
document.addEventListener("DOMContentLoaded", () => {
    console.log("FINDORA initialized successfully!");

    checkBackend();
});

