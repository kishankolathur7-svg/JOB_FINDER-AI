const draftInput = document.querySelector("#draft");
const downloadButton = document.querySelector("#download-resume");
const statusOutput = document.querySelector("#export-status");

const rewriteButton = document.querySelector("#rewrite-bullet");
const rewriteOutput = document.querySelector("#rewrite");
const rewriteStatus = document.querySelector("#rewrite-status");
const applyButton = document.querySelector("#apply-rewrite");

const undoButton = document.querySelector("#undo-rewrite");
const JF = window.JobFinder;
let pendingRewrite = null;
let previousVersion = null;

function resetUndo() {
    previousVersion = null;
    undoButton.disabled = true;
}

const handoff = JF.take("editor");
if (typeof handoff.resume === "string") {
    draftInput.value = handoff.resume;
    statusOutput.textContent = "Draft opened from the résumé checker.";
}

async function downloadResume() {
    const resume = draftInput.value.trim();

    if (!resume) {
        statusOutput.textContent = "Type or paste your resume first.";
        draftInput.focus();
        return;
    }

    downloadButton.disabled = true;
    statusOutput.textContent = "Creating your Word document…";

    try {
        const response = await fetch("/api/export-resume", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ resume }),
        });

        if (!response.ok) {
            const result = await response.json().catch(() => ({}));
            throw new Error(result.error || "Export failed (HTTP " + response.status + ").");
        }

        const wordFile = await response.blob();
        const fileUrl = URL.createObjectURL(wordFile);
        const link = document.createElement("a");

        link.href = fileUrl;
        link.download = "edited-resume.docx";
        document.body.appendChild(link);
        link.click();
        link.remove();

        setTimeout(() => URL.revokeObjectURL(fileUrl), 1000);
        statusOutput.textContent = "Download started. Check your browser’s downloads.";
    } catch (error) {
        statusOutput.textContent = error.message;
    } finally {
        downloadButton.disabled = false;
    }
}

function clearRewrite() {
    pendingRewrite = null;
    rewriteOutput.value = "";
    applyButton.disabled = true;
}

async function requestRewrite() {
    clearRewrite();

    const originalDraft = draftInput.value;
    const selectionStart = draftInput.selectionStart;
    const selected = originalDraft.slice(selectionStart, draftInput.selectionEnd);
    const bullet = selected.trim();

    if (!bullet || bullet.length > 500 || /[\r\n]/.test(bullet)) {
        rewriteStatus.textContent = "Highlight one bullet of up to 500 characters.";
        draftInput.focus();
        return;
    }

    // Preserve spaces and line breaks around the selected bullet.
    const start = selectionStart + selected.length - selected.trimStart().length;
    const end = start + bullet.length;

    rewriteButton.disabled = true;
    rewriteStatus.textContent = "Generating a suggestion. The first request can take longer…";

    try {
        const response = await fetch("/api/rewrite-bullet", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ bullet }),
        });
        const result = await response.json().catch(() => ({}));

        if (!response.ok) {
            throw new Error(result.error || "Rewrite failed (HTTP " + response.status + ").");
        }

        const suggestion = typeof result.suggestion === "string" ? result.suggestion.trim() : "";
        if (!suggestion || /[\r\n]/.test(suggestion)) {
            throw new Error("The model did not return one line. Try again.");
        }

        if (draftInput.value !== originalDraft) {
            rewriteStatus.textContent = "Your draft changed. Highlight a bullet and try again.";
            return;
        }

        pendingRewrite = { originalDraft, start, end, suggestion };
        rewriteOutput.value = suggestion;
        applyButton.disabled = false;
        rewriteStatus.textContent = "Review the suggestion before applying it.";
    } catch (error) {
        rewriteStatus.textContent = error.message;
    } finally {
        rewriteButton.disabled = false;
    }
}

function applyRewrite() {
    if (!pendingRewrite) return;

    const { originalDraft, start, end, suggestion } = pendingRewrite;
    if (draftInput.value !== originalDraft) {
        clearRewrite();
        rewriteStatus.textContent = "Your draft changed. Highlight a bullet and try again.";
        return;
    }

    draftInput.setRangeText(suggestion, start, end, "select");
    previousVersion = { before: originalDraft, after: draftInput.value, start, end };
    undoButton.disabled = false;
    clearRewrite();
    rewriteStatus.textContent = "Suggestion applied to the selected bullet.";
    draftInput.focus();
}

downloadButton.addEventListener("click", downloadResume);
rewriteButton.addEventListener("click", requestRewrite);
applyButton.addEventListener("click", applyRewrite);

undoButton.addEventListener("click", () => {
    if (!previousVersion || draftInput.value !== previousVersion.after) return;
    const { before, start, end } = previousVersion;
    draftInput.value = before;
    draftInput.setSelectionRange(start, end);
    resetUndo();
    clearRewrite();
    rewriteStatus.textContent = "Last rewrite undone.";
    draftInput.focus();
});

document.querySelector("#editor-sample").addEventListener("click", () => {
    if (draftInput.value && !window.confirm("Replace this draft with the example résumé?")) return;
    draftInput.value = JF.sampleResume;
    clearRewrite();
    resetUndo();
    rewriteStatus.textContent = "Example loaded. Highlight a bullet to rewrite it.";
});

draftInput.addEventListener("input", () => {
    resetUndo();
    if (pendingRewrite) {
        clearRewrite();
        rewriteStatus.textContent = "Your draft changed. Highlight a bullet and try again.";
    }
});