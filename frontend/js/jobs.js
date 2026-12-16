const JF = window.JobFinder;
const form = document.querySelector("#jobs-form");
const searchForm = document.querySelector("#search-form");
const resumeInput = document.querySelector("#jobs-resume");
const listings = document.querySelector("#job-listings");
const addButton = document.querySelector("#add-job");
const rankButton = document.querySelector("#rank-jobs");
const searchButton = document.querySelector("#search-jobs");
const statusOutput = document.querySelector("#jobs-status");
const emptyOutput = document.querySelector("#jobs-empty");
const resultsOutput = document.querySelector("#jobs-results");
const jobTemplate = listings.firstElementChild.cloneNode(true);
let busy = false;

const handoff = JF.take("jobs");
if (typeof handoff.resume === "string") {
    resumeInput.value = handoff.resume;
    statusOutput.textContent = "Résumé opened from the checker.";
}

function updateControls() {
    Array.from(listings.children).forEach((listing, index) => {
        listing.querySelector("legend").textContent = "Job " + (index + 1);
    });
    addButton.disabled = busy || listings.children.length >= 20;
    rankButton.disabled = busy;
    searchButton.disabled = busy;
    for (const button of listings.querySelectorAll("[data-remove-job]")) button.disabled = busy;
}
function addJob() {
    if (busy || listings.children.length >= 20) return;
    const listing = jobTemplate.cloneNode(true);
    const title = listing.querySelector("[data-job-title]");
    const remove = JF.element("button", "Remove this job", "btn quiet");
    remove.type = "button";
    remove.dataset.removeJob = "";
    remove.addEventListener("click", () => {
        listing.remove();
        updateControls();
        addButton.focus();
    });
    listing.append(remove);
    listings.append(listing);
    updateControls();
    title.focus();
}

function renderResults(results, live, resume) {
    resultsOutput.replaceChildren();
    emptyOutput.hidden = results.length !== 0;
    if (!results.length) {
        emptyOutput.textContent = live
            ? "No listings matched these filters. Try a broader role or remove one filter."
            : "No job descriptions were ranked.";
        return;
    }
    for (const result of results) {
        const job = result.job;
        const item = JF.element("li", undefined, "job-card");
        const header = JF.element("header");
        header.append(JF.element("h3", job.title));
        if (Number.isFinite(result.score)) {
            header.append(JF.element("span", result.score + "% match", "tag"));
        } else if (resume) {
            header.append(JF.element("span", "Not scored", "tag"));
        }
        item.append(header);
        if (live) {
            const type = Array.isArray(job.type) ? job.type.join(", ") : job.type;
            const meta = [job.company, job.location, type].filter(Boolean).join(" · ");
            if (meta) item.append(JF.element("p", meta));
            if (job.description) item.append(JF.element("p", job.description.length > 220
                ? job.description.slice(0, 220).trimEnd() + "…" : job.description));
        }
        if (Number.isFinite(result.score)) {
            const matched = Array.isArray(result.matches) ? result.matches : [];
            const missing = Array.isArray(result.missing) ? result.missing : [];
            item.append(JF.element("p", "Matched: " + (matched.join(", ") || "None")));
            item.append(JF.element("p", "Not found: " + (missing.join(", ") || "None")));
        } else if (resume) {
            item.append(JF.element("p", "No recognised skills were found in this description."));
        }
        const actions = JF.element("div", undefined, "actions");
        if (job.description) {
            const check = JF.element("button", "Check fit", "btn secondary");
            check.type = "button";
            check.addEventListener("click", () => JF.go("checker", {
                resume: resumeInput.value, job: job.description,
            }, statusOutput));
            actions.append(check);
        }
        const url = JF.safeLink(job.url);
        if (live && url) {
            const link = JF.element("a", "View on Jobicy ↗", "btn quiet");
            link.href = url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            actions.append(link);
        }
        const tracking = new URLSearchParams({title: job.title || ""});
        if (job.company) tracking.set("company", job.company);
        if (url) tracking.set("url", url);
        const track = JF.element("a", "Track this job ↗", "btn secondary");
        track.href = "/dashboard?" + tracking.toString() + "#add-job";
        track.target = "_blank";
        track.rel = "noopener noreferrer";
        actions.append(track);
        item.append(actions);
        resultsOutput.append(item);
    }
}

async function runRequest(path, payload, live) {
    if (busy) return;
    busy = true;
    updateControls();
    resultsOutput.replaceChildren();
    emptyOutput.hidden = true;
    statusOutput.textContent = live ? "Searching the remote feed…" : "Ranking your pasted listings…";
    try {
        const data = await JF.post(path, payload);
        if (!Array.isArray(data.results)) throw new Error("The server did not return job results.");
        renderResults(data.results, live, payload.resume);
        const count = data.results.length;
        statusOutput.textContent = live
            ? count + (count === 1 ? " remote listing" : " remote listings") + " from Jobicy." +
                (data.stale ? " Showing cached listings because the feed is unavailable." : "") +
                (payload.resume && count ? " Matches use the résumé submitted for this search." : "")
            : "Ranked " + count + (count === 1 ? " pasted listing." : " pasted listings.");
    } catch (error) {
        statusOutput.textContent = error.message;
        emptyOutput.hidden = false;
        emptyOutput.textContent = live
            ? "Try again later or rank the job descriptions you already have."
            : "Check your résumé and listings, then try again.";
    } finally {
        busy = false;
        updateControls();
    }
}

form.addEventListener("submit", (event) => {
    event.preventDefault();
    const resume = resumeInput.value.trim();
    const jobs = Array.from(listings.children, (listing) => ({
        title: listing.querySelector("[data-job-title]").value.trim(),
        description: listing.querySelector("[data-job-description]").value.trim(),
    }));
    if (!resume || jobs.some((job) => !job.title || !job.description)) {
        statusOutput.textContent = "Enter your résumé and a title and description for every job.";
        if (!resume) resumeInput.focus();
        return;
    }
    runRequest("/api/rank-jobs", {resume, jobs}, false);
});

searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = {
        resume: resumeInput.value.trim(),
        role: document.querySelector("#role").value.trim(),
        location: document.querySelector("#location").value.trim(),
        interests: document.querySelector("#interests").value.trim(),
        employment_type: document.querySelector("#employment-type").value,
    };
    if (!Object.values(payload).some(Boolean)) {
        statusOutput.textContent = "Enter a role, eligible location, skill, employment type, or résumé to search.";
        document.querySelector("#role").focus();
        return;
    }
    runRequest("/api/search-jobs", payload, true);
});
addButton.addEventListener("click", addJob);
updateControls();