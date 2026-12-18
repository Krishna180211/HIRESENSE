// ========================================
// HIRESENSE - FRONTEND JAVASCRIPT
// ========================================

// 1. SIDEBAR NAVIGATION

const sidebar = document.getElementById("sidebar");
const menuToggle = document.getElementById("menuToggle");

menuToggle.addEventListener("click", () => {
    sidebar.classList.toggle("open");
});


// Navigation between pages

const pageMap = {
    dashboard: "dashboard",
    resume: "resume",
    jobs: "jobs-page",
    skills: "dashboard",
    github: "github",
    insights: "dashboard"
};

const sectionScrollTargets = {
    skills: "skills",
    insights: "insights"
};

function navigateTo(sectionName) {

    const targetId = pageMap[sectionName] || sectionName;

    // Hide all main pages
    document.querySelectorAll(".page-section").forEach(section => {
        section.classList.add("hidden-section");
    });

    // Show the selected page
    const targetPage = document.getElementById(targetId);

    if (targetPage) {
        targetPage.classList.remove("hidden-section");
    }

    // Update active sidebar link
    document.querySelectorAll(".nav-link").forEach(link => {
        link.classList.remove("active");
    });

    const activeLink = document.querySelector(
        `.nav-link[data-section="${sectionName}"]`
    );

    if (activeLink) {
        activeLink.classList.add("active");
    }

    // Close mobile sidebar
    sidebar.classList.remove("open");

    // Scroll to the selected dashboard panel or page top
    const scrollTargetId = sectionScrollTargets[sectionName];

    if (scrollTargetId) {
        const scrollTarget = document.getElementById(scrollTargetId);

        if (scrollTarget) {
            scrollTarget.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }
    } else {
        window.scrollTo({
            top: 0,
            behavior: "smooth"
        });
    }
}

// Sidebar links
document.querySelectorAll(".nav-link[data-section]").forEach(link => {

    link.addEventListener("click", function(event) {

        event.preventDefault();

        const section = this.dataset.section;

        navigateTo(section);
    });

});



// 2. TOAST NOTIFICATIONS

let toastTimer;

function showToast(message) {

    const toast = document.getElementById("toast");

    toast.textContent = message;

    toast.classList.add("show");

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {
        toast.classList.remove("show");
    }, 3000);
}


// 3. RESUME FILE UPLOAD

const resumeFile = document.getElementById("resumeFile");
const fileName = document.getElementById("fileName");

resumeFile.addEventListener("change", function() {

    const file = this.files[0];

    if (!file) {
        fileName.textContent = "No file selected";
        return;
    }

    if (file.type !== "application/pdf") {

        showToast("Please upload a PDF file.");

        this.value = "";

        fileName.textContent = "No file selected";

        return;
    }

    fileName.textContent = "Selected: " + file.name;

    showToast("Resume uploaded successfully!");

});


// 4. RESUME ANALYSIS BUTTON

const analyzeBtn = document.getElementById("analyzeBtn");

analyzeBtn.addEventListener("click", async function() {

    const file = resumeFile.files[0];

    if (!file) {
        showToast("Please select your resume first.");
        return;
    }

    const originalText = analyzeBtn.innerHTML;

    analyzeBtn.disabled = true;

    analyzeBtn.innerHTML =
        '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';

    try {

        /*
        BACKEND INTEGRATION:

        Later, connect this to your Flask API.

        Example:

        const formData = new FormData();
        formData.append("resume", file);

        const response = await fetch(
            "http://127.0.0.1:5000/api/analyze",
            {
                method: "POST",
                body: formData
            }
        );

        const result = await response.json();

        */

        showToast("Frontend ready. Connect your Flask API to analyze resumes.");

    }

    catch (error) {

        console.error("Resume analysis error:", error);

        showToast("Something went wrong.");

    }

    finally {

        analyzeBtn.disabled = false;

        analyzeBtn.innerHTML = originalText;

    }

});


// 5. JOB SEARCH


// 5. JOB SEARCH - LIVE API INTEGRATION

const jobSearch = document.getElementById("jobSearch");

const API_URL = "http://localhost:3000/api/jobs/search";

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function displayJobs(jobList) {

    const container = document.getElementById("allJobs");

    if (!jobList || jobList.length === 0) {
        container.innerHTML =
            '<p class="muted">No matching jobs found. Try another search.</p>';
        return;
    }

    container.innerHTML = jobList.map(job => {

        const title = escapeHTML(job.Title || "Untitled Position");
        const company = escapeHTML(job.Company || "Company not specified");
        const location = escapeHTML(job.Location || "Location not specified");
        const experience = escapeHTML(job.ExperienceLevel || "Not specified");

        const score = Number(job.hybrid_score || 0).toFixed(2);

        const skills = (job.Skills || job.Keywords || "")
            .split(/[, ]+/)
            .filter(Boolean);

        const applicationURL =
            typeof job.ApplicationURL === "string" &&
            /^https?:\/\//i.test(job.ApplicationURL)
                ? escapeHTML(job.ApplicationURL)
                : "";

        return `
            <div class="job-card">

                <div class="company-icon red-company">
                    <i class="fa-solid fa-briefcase"></i>
                </div>

                <div class="job-details">

                    <h4>${title}</h4>

                    <p>${company} · ${location}</p>

                    <p>Experience: ${experience}</p>

                    <div class="job-tags">
                        ${skills.map(skill =>
                            `<span>${escapeHTML(skill)}</span>`
                        ).join("")}
                    </div>

                    ${applicationURL
                        ? `<a href="${applicationURL}" target="_blank"
                             rel="noopener noreferrer">View Opportunity ↗</a>`
                        : ""
                    }

                </div>

                <div class="job-score">
                    <strong>${score}</strong>
                    <small>Hybrid Score</small>
                </div>

            </div>
        `;

    }).join("");
}


async function searchJobs(query) {

    const container = document.getElementById("allJobs");

    if (!query.trim()) {
        container.innerHTML =
            '<p class="muted">Enter a job title or skill to find opportunities.</p>';
        return;
    }

    container.innerHTML =
        '<p class="muted">Searching live opportunities...</p>';

    try {

        const response = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                query: query.trim()
            })
        });

        if (!response.ok) {
            throw new Error(`API error: ${response.status}`);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.message || "Job search failed");
        }

        displayJobs(data.jobs || []);

    } catch (error) {

        console.error("HireSense job search error:", error);

        container.innerHTML =
            '<p class="muted">Unable to load jobs. Please check whether the HireSense API is running.</p>';

    }
}


// Search whenever the user types

let searchTimeout;

jobSearch.addEventListener("input", function () {

    clearTimeout(searchTimeout);

    const query = this.value;

    searchTimeout = setTimeout(() => {
        searchJobs(query);
    }, 400);

});

// 6. GITHUB PROFILE ANALYSIS

const githubAnalyze = document.getElementById("githubAnalyze");

githubAnalyze.addEventListener("click", async function() {

    const githubUrl = document.getElementById("githubUrl").value.trim();

    if (!githubUrl) {

        showToast("Please enter your GitHub profile URL.");

        return;
    }

    if (!/^https:\/\/(www\.)?github\.com\/[A-Za-z0-9-]+\/?$/.test(githubUrl)) {

        showToast("Please enter a valid GitHub profile URL.");

        return;
    }

    const originalText = githubAnalyze.innerHTML;

    githubAnalyze.disabled = true;

    githubAnalyze.innerHTML =
        '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';

    try {

        /*
        BACKEND INTEGRATION:

        Later connect this to your Python GitHub
        extraction and skill detection functions.

        Example:

        const response = await fetch(
            "http://127.0.0.1:5000/api/github/analyze",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    github_url: githubUrl
                })
            }
        );

        const result = await response.json();

        */

        showToast("GitHub frontend ready. Connect your backend API.");

    }

    catch (error) {

        console.error("GitHub analysis error:", error);

        showToast("GitHub analysis failed.");

    }

    finally {

        githubAnalyze.disabled = false;

        githubAnalyze.innerHTML = originalText;

    }

});


// 7. SIMPLE SCROLL REVEAL ANIMATION

const revealElements = document.querySelectorAll(".reveal");

if ("IntersectionObserver" in window) {

    const observer = new IntersectionObserver((entries) => {

        entries.forEach(entry => {

            if (entry.isIntersecting) {

                entry.target.classList.add("visible");

                observer.unobserve(entry.target);

            }

        });

    }, {
        threshold: 0.1
    });

    revealElements.forEach(element => {
        observer.observe(element);
    });

}


// 8. INITIALIZATION

document.addEventListener("DOMContentLoaded", () => {

    console.log("HireSense frontend initialized successfully.");

    console.log("Dashboard loaded.");

    console.log("Waiting for Flask backend integration.");

});