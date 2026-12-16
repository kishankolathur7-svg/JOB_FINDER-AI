/* Shared browser helpers. Session storage is used only for explicit, one-time page handoffs. */
window.JobFinder = (() => {
    const sampleResume = "Asha Rao\nData Analyst Intern\n• Built a student records tool using Python.\n• Wrote SQL queries to summarise student data.";
    const sampleJob = "Data Analyst Intern\nRequired skills: Python, SQL, and Flask.";
    const key = (page) => "job-finder-handoff:" + page;

    async function post(path, payload) {
        const multipart = payload instanceof FormData;
        const response = await fetch(path, {
            method: "POST",
            ...(multipart ? {} : { headers: { "Content-Type": "application/json" } }),
            body: multipart ? payload : JSON.stringify(payload),
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(result.error || "Request failed (HTTP " + response.status + ").");
        return result;
    }

    function go(page, payload, status) {
        try {
            sessionStorage.setItem(key(page), JSON.stringify(payload));
            window.location.assign(page + ".html");
        } catch {
            status.textContent = "Could not open this draft automatically. Copy the text and open the other tool manually.";
        }
    }

    function take(page) {
        try {
            const raw = sessionStorage.getItem(key(page));
            sessionStorage.removeItem(key(page));
            return raw ? JSON.parse(raw) : {};
        } catch {
            return {};
        }
    }

    function element(tag, text, className) {
        const el = document.createElement(tag);
        if (text !== undefined) el.textContent = text;
        if (className) el.className = className;
        return el;
    }

    function safeLink(value) {
        try {
            const link = new URL(value);
            return link.protocol === "https:" && !link.username && !link.password ? link.href : null;
        } catch {
            return null;
        }
    }

    return { sampleResume, sampleJob, post, go, take, element, safeLink };
})();


// The dashboard works when the project is started with portal.py.
const mainNav = document.querySelector('nav[aria-label="Main navigation"]');
if (mainNav) {
    const dashboard = document.createElement("a");
    dashboard.href = "/dashboard";
    dashboard.textContent = "Dashboard";
    mainNav.append(dashboard);
}