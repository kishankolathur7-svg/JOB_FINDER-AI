const resumeInput = document.querySelector("#resume-text");
const jobInput = document.querySelector("#job-description");
const checkButton = document.querySelector("#check-match");
const scoreOutput = document.querySelector("#match-score");
const tipsOutput = document.querySelector("#match-tips");

async function checkMatch() {
    checkButton.disabled = true;
    scoreOutput.textContent = "Checking…";
    tipsOutput.textContent = "";

    try {
        const response = await fetch("/api/check-match", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                resume: resumeInput.value,
                job: jobInput.value,
            }),
        });

        const result = await response.json();

        if (!response.ok) {
            scoreOutput.textContent = "No score yet.";
            tipsOutput.textContent = result.error || "The check failed.";
            return;
        }

        scoreOutput.textContent = result.score + "% skill match";

        const matched = result.matched.join(", ") || "None";
        const missing = result.missing.join(", ") || "None";

        tipsOutput.textContent =
            "Matched: " + matched + ". Not found in your resume: " +
            missing + ". Only add a skill if you’ve actually used it.";
    } catch {
        scoreOutput.textContent = "Couldn’t reach the checker.";
        tipsOutput.textContent = "Run Flask and open the page at http://127.0.0.1:5051/checker.html.";
    } finally {
        checkButton.disabled = false;
    }
}

checkButton.addEventListener("click", checkMatch);