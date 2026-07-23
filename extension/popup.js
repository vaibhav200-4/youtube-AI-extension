const API_URL = "http://127.0.0.1:8000";

async function getCurrentYouTubeUrl() {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const youtubeUrl = tabs[0]?.url;
    let parsedUrl;

    try {
        parsedUrl = new URL(youtubeUrl);
    } catch {
        parsedUrl = null;
    }

    const isSupportedYouTubeUrl = parsedUrl
        && ["youtube.com", "www.youtube.com", "m.youtube.com"].includes(parsedUrl.hostname)
        && (
            (parsedUrl.pathname === "/watch" && parsedUrl.searchParams.has("v"))
            || parsedUrl.pathname.startsWith("/shorts/")
            || parsedUrl.pathname.startsWith("/live/")
        );

    if (!isSupportedYouTubeUrl) {
        document.getElementById("answer").textContent = "Please open a YouTube video first.";
        document.getElementById("answerArea").classList.remove("hidden");
        return null;
    }

    return youtubeUrl;
}

async function sendRequest(endpoint, payload, responseKey) {
    const askBtn = document.getElementById("askBtn");
    const summarizeBtn = document.getElementById("summarizeBtn");
    const btnText = document.getElementById("btnText");
    const spinner = document.getElementById("loadingSpinner");
    const answerArea = document.getElementById("answerArea");
    const answerDiv = document.getElementById("answer");
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 60000);

    askBtn.disabled = true;
    summarizeBtn.disabled = true;
    btnText.classList.add("hidden");
    spinner.classList.remove("hidden");
    answerArea.classList.add("hidden");

    try {
        const response = await fetch(`${API_URL}${endpoint}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
            signal: controller.signal
        });
        const contentType = response.headers.get("content-type") || "";
        const data = contentType.includes("application/json")
            ? await response.json()
            : { detail: await response.text() };

        if (!response.ok) {
            throw new Error(data.message || data.detail || "Request failed.");
        }

        answerDiv.textContent = data.data?.[responseKey] || "Unexpected response from server.";
        answerArea.classList.remove("hidden");
    } catch (error) {
        console.error(error);
        answerDiv.textContent = error.name === "AbortError"
            ? "Request timed out. Please try again."
            : error.message || "Could not connect to AI backend.";
        answerArea.classList.remove("hidden");
    } finally {
        clearTimeout(timeout);
        askBtn.disabled = false;
        summarizeBtn.disabled = false;
        btnText.classList.remove("hidden");
        spinner.classList.add("hidden");
    }
}

document.getElementById("askBtn").addEventListener("click", async () => {
    const question = document.getElementById("question").value.trim();
    if (!question) return;

    const youtubeUrl = await getCurrentYouTubeUrl();
    if (!youtubeUrl) return;

    await sendRequest("/ask", { youtube_url: youtubeUrl, question }, "answer");
});

document.getElementById("summarizeBtn").addEventListener("click", async () => {
    const youtubeUrl = await getCurrentYouTubeUrl();
    if (!youtubeUrl) return;

    await sendRequest("/summarize", { youtube_url: youtubeUrl }, "summary");
});

document.getElementById("copyBtn").addEventListener("click", () => {
    const answerText = document.getElementById("answer").innerText;
    navigator.clipboard.writeText(answerText).then(() => {
        const btn = document.getElementById("copyBtn");
        const original = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => btn.textContent = original, 1800);
    });
});

