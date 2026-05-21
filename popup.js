document.getElementById("askBtn").addEventListener("click", async () => {
    const questionInput = document.getElementById("question");
    const question = questionInput.value.trim();
    
    if (!question) return;

    const btn = document.getElementById("askBtn");
    const btnText = document.getElementById("btnText");
    const spinner = document.getElementById("loadingSpinner");
    const answerArea = document.getElementById("answerArea");
    const answerDiv = document.getElementById("answer");

    // === Step 1: Get current tab ===
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const videoUrl = tabs[0].url;

    // === Step 2: YouTube URL Validation ===
    if (!videoUrl.includes("youtube.com/watch")) {
        answerDiv.innerHTML = "⚠️ Please open a YouTube video first.";
        answerArea.classList.remove("hidden");
        return;
    }

    // === Step 3: Loading State ===
    btn.disabled = true;
    btnText.classList.add("hidden");
    spinner.classList.remove("hidden");
    answerArea.classList.add("hidden"); // Hide previous answer

    // === Step 4: Timeout Protection ===
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 60000); // 60 seconds

    try {
        const response = await fetch("http://127.0.0.1:8000/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                video_url: videoUrl,
                question: question
            }),
            signal: controller.signal
        });

        const data = await response.json();

        // Safe answer handling
        if (data.answer) {
            answerDiv.innerHTML = data.answer.replace(/\n/g, "<br>");
        } 
        else if (data.error) {
            answerDiv.innerHTML = `❌ ${data.error}`;
        } 
        else {
            answerDiv.innerHTML = "⚠️ Unexpected response from server.";
        }

        answerArea.classList.remove("hidden");

    } catch (error) {
        console.error(error);
        if (error.name === "AbortError") {
            answerDiv.innerHTML = "⏱️ Request timed out. Please try again.";
        } else {
            answerDiv.innerHTML = "❌ Could not connect to AI backend.<br>Make sure FastAPI server is running.";
        }
        answerArea.classList.remove("hidden");
    } finally {
        clearTimeout(timeout);
        btn.disabled = false;
        btnText.classList.remove("hidden");
        spinner.classList.add("hidden");
    }
});

// Copy Button
document.getElementById("copyBtn").addEventListener("click", () => {
    const answerText = document.getElementById("answer").innerText;
    navigator.clipboard.writeText(answerText).then(() => {
        const btn = document.getElementById("copyBtn");
        const original = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => btn.textContent = original, 1800);
    });
});