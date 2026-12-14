const form = document.querySelector("#jobs-form");
const resumeInput = document.querySelector("#jobs-resume");
const listings = document.querySelector("#job-listings");
const addButton = document.querySelector("#add-job");
const rankButton = document.querySelector("#rank-jobs");
const statusOutput = document.querySelector("#jobs-status");
const emptyOutput = document.querySelector("#jobs-empty");
const resultsOutput = document.querySelector("#jobs-results");

const jobTemplate = listings.firstElementChild.cloneNode(true);
const maxJobs = 20;
let busy = false;

function updateListingControls() {
    Array.from(listings.children).forEach((listing, index) => {
        listing.querySelector("legend").textContent = `Job ${index + 1}`;
    });
    addButton.disabled = busy || listings.children.length >= maxJobs;
    rankButton.disabled = busy;
}

function addJob() {
    if (busy || listings.children.length >= maxJobs) return;

    const listing = jobTemplate.cloneNode(true);
    const titleInput = listing.querySelector("[data-job-title]");
    titleInput.value = "";
    listing.querySelector("[data-job-description]").value = "";

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.textContent = "Remove this job";
    removeButton.addEventListener("click", () => {
        if (busy) return;
        listing.remove();
        updateListingControls();
        addButton.focus();
    });

    listing.append(removeButton);
    listings.append(listing);
    updateListingControls();
    titleInput.focus();
}

function renderResults(results) {
    resultsOutput.replaceChildren();
    emptyOutput.hidden = results.length > 0;

    for (const result of results) {
        const item = document.createElement("li");
        const heading = document.createElement("h3");
        const matched = document.createElement("p");
        const missing = document.createElement("p");

        const score = result.score === null ? "Not scored" : `${result.score}%`;
        heading.textContent = `${result.job.title}: ${score}`;
        matched.textContent = `Matched: ${result.matches.join(", ") || "None"}`;
        missing.textContent = result.score === null
            ? "No skills from the current skill list were found in this listing."
            : `Missing: ${result.missing.join(", ") || "None"}`;

        item.append(heading, matched, missing);
        resultsOutput.append(item);
    }
}

async function submitJobs(event) {
    event.preventDefault();
    if (busy) return;

    const resume = resumeInput.value.trim();
    const jobs = Array.from(listings.children, (listing) => ({
        title: listing.querySelector("[data-job-title]").value.trim(),
        description: listing.querySelector("[data-job-description]").value.trim(),
    }));

    if (!resume || jobs.some((job) => !job.title || !job.description)) {
        statusOutput.textContent = "Enter your resume and a title and description for each job.";
        return;
    }

    busy = true;
    updateListingControls();
    renderResults([]);
    statusOutput.textContent = "Ranking your jobs…";

    try {
        const response = await fetch("/api/rank-jobs", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ resume, jobs }),
        });
        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            throw new Error(data.error || `Ranking failed (HTTP ${response.status}).`);
        }
        if (!Array.isArray(data.results)) {
            throw new Error("The server did not return a ranking.");
        }

        renderResults(data.results);
        statusOutput.textContent = `Ranked ${data.results.length} job listing(s).`;
    } catch (error) {
        statusOutput.textContent = error.message;
    } finally {
        busy = false;
        updateListingControls();
    }
}

addButton.addEventListener("click", addJob);
form.addEventListener("submit", submitJobs);
updateListingControls();