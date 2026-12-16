const JF = window.JobFinder;
const resumeInput = document.querySelector("#resume-text");
const fileInput = document.querySelector("#resume-file");
const jobInput = document.querySelector("#job-description");
const checkButton = document.querySelector("#check-match");
const sampleButton = document.querySelector("#load-sample");
const scoreOutput = document.querySelector("#match-score");
const meter = document.querySelector("#match-meter");
const tipsOutput = document.querySelector("#match-tips");
const uploadStatus = document.querySelector("#upload-status");
const details = document.querySelector("#match-details");
const evidenceSection = document.querySelector("#evidence-section");
const aiButton = document.querySelector("#get-ai-suggestions");
const aiStatus = document.querySelector("#ai-status");
const aiOutput = document.querySelector("#ai-output");
let reportVersion = 0;
let aiBusy = false;
let uploadBusy = false;
let checkBusy = false;

function syncControls() {
    checkButton.disabled = uploadBusy || checkBusy;
    fileInput.disabled = uploadBusy || checkBusy;
    sampleButton.disabled = uploadBusy || checkBusy;
    aiButton.disabled = uploadBusy || checkBusy || aiBusy || details.hidden;
}

function resetReport(message = "Add a résumé and target role to get started.") {
    reportVersion += 1;
    aiStatus.textContent = "";
    aiOutput.textContent = "";
    aiOutput.hidden = true;
    scoreOutput.textContent = "No score yet";
    meter.hidden = true;
    details.hidden = true;
    tipsOutput.textContent = message;
    syncControls();
}

function skillChips(selector, skills, missing = false) {
    const container = document.querySelector(selector);
    const list = Array.isArray(skills) && skills.length ? skills : ["None"];
    container.replaceChildren(...list.map((skill) => JF.element("span", skill, missing ? "chip missing" : "chip")));
}

function renderReport(result) {
    if (!Number.isFinite(result.score)) throw new Error("The server did not return a match score.");
    scoreOutput.textContent = result.score + "% skill match";
    meter.value = result.score;
    meter.hidden = false;
    tipsOutput.textContent = "";
    skillChips("#matched-skills", result.matched);
    skillChips("#missing-skills", result.missing, true);

    const evidence = Object.entries(result.evidence || {});
    document.querySelector("#match-evidence").replaceChildren(...evidence.map(([skill, excerpt]) => {
        const item = JF.element("li");
        item.append(JF.element("strong", skill), JF.element("p", excerpt));
        return item;
    }));
    evidenceSection.hidden = !evidence.length;

    const tips = Array.isArray(result.tips) && result.tips.length ? result.tips : [
        {title:"Keep skills truthful", detail:"Only add a skill if you’ve used it. Show an example instead of listing unsupported keywords."}
    ];
    document.querySelector("#action-tips").replaceChildren(...tips.map((tip) => {
        const item = JF.element("li");
        item.append(JF.element("strong", tip.title), JF.element("p", tip.detail));
        return item;
    }));
    details.hidden = false;
    if (aiBusy) aiStatus.textContent = "A previous AI request is still finishing.";
    syncControls();
}

async function uploadResume() {
    const file = fileInput.files[0];
    if (!file || uploadBusy || checkBusy) return;
    if (file.size > 5 * 1024 * 1024) {
        uploadStatus.textContent = "Choose a file smaller than 5 MB.";
        fileInput.value = "";
        return;
    }
    const currentResume = resumeInput.value;
    const data = new FormData();
    data.append("resume_file", file);
    uploadBusy = true;
    syncControls();
    uploadStatus.textContent = "Extracting résumé text…";
    try {
        const result = await JF.post("/api/upload-resume", data);
        if (typeof result.text !== "string") throw new Error("No résumé text was returned.");
        if (resumeInput.value !== currentResume) {
            uploadStatus.textContent = "You edited the résumé while the file was loading, so your text was kept.";
            return;
        }
        resumeInput.value = result.text;
        resetReport("Review the extracted text and add a target role.");
        uploadStatus.textContent = "Résumé text extracted from " + file.name + ".";
    } catch (error) {
        uploadStatus.textContent = error.message;
    } finally {
        uploadBusy = false;
        fileInput.value = "";
        syncControls();
    }
}

async function checkMatch() {
    const resume = resumeInput.value.trim();
    const job = jobInput.value.trim();
    if (!resume || !job) {
        resetReport("Enter both your résumé and the job description.");
        (resume ? jobInput : resumeInput).focus();
        return;
    }
    checkBusy = true;
    syncControls();
    resetReport("Checking your match…");
    try {
        const result = await JF.post("/api/check-match", { resume, job });
        if (resumeInput.value.trim() !== resume || jobInput.value.trim() !== job) {
            resetReport("Your text changed. Run the match again to see the current results.");
            return;
        }
        renderReport(result);
    } catch (error) {
        resetReport(error.message);
    } finally {
        checkBusy = false;
        syncControls();
    }
}

async function getAiSuggestions() {
    if (aiButton.disabled) return;
    const version = reportVersion;
    const resume = resumeInput.value.trim();
    const job = jobInput.value.trim();
    aiBusy = true;
    syncControls();
    aiStatus.textContent = "Generating a local suggestion. The first request may take longer.";
    aiOutput.textContent = "";
    aiOutput.hidden = true;
    try {
        const result = await JF.post("/api/ai-suggestions", { resume, job });
        if (version !== reportVersion) return;
        if (typeof result.suggestion !== "string" || !result.suggestion.trim()) {
            throw new Error("No suggestion was returned. Try again.");
        }
        aiOutput.textContent = result.suggestion;
        aiOutput.hidden = false;
        aiStatus.textContent = "AI suggestion ready. The match report is unchanged.";
    } catch (error) {
        if (version === reportVersion) aiStatus.textContent = error.message;
    } finally {
        aiBusy = false;
        if (version !== reportVersion) aiStatus.textContent = "";
        syncControls();
    }
}

const handoff = JF.take("checker");
if (typeof handoff.resume === "string") resumeInput.value = handoff.resume;
if (typeof handoff.job === "string") jobInput.value = handoff.job;
if (resumeInput.value && jobInput.value) resetReport("Listing loaded. Select Analyse match when ready.");
fileInput.addEventListener("change", uploadResume);
checkButton.addEventListener("click", checkMatch);
aiButton.addEventListener("click", getAiSuggestions);
[resumeInput, jobInput].forEach((input) => input.addEventListener("input", () => {
    if (!details.hidden) resetReport("Inputs changed. Run the match again for an updated score.");
}));
sampleButton.addEventListener("click", () => {
    if ((resumeInput.value || jobInput.value) && !window.confirm("Replace both inputs with example text?")) return;
    resumeInput.value = JF.sampleResume;
    jobInput.value = JF.sampleJob;
    uploadStatus.textContent = "";
    resetReport("Example loaded. Select Analyse match to see the results.");
});
document.querySelector("#edit-handoff").addEventListener("click", () => JF.go("editor", {resume: resumeInput.value}, tipsOutput));
document.querySelector("#jobs-handoff").addEventListener("click", () => JF.go("jobs", {resume: resumeInput.value}, tipsOutput));