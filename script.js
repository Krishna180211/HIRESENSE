// ========================================
// HIRESENSE - FRONTEND JAVASCRIPT
// ========================================
console.log("PAGE LOADED:", new Date().toLocaleTimeString());
console.log("CURRENT URL:", window.location.href);
// 1. SIDEBAR NAVIGATION

const sidebar = document.getElementById("sidebar");
const menuToggle = document.getElementById("menuToggle");

if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => {
        sidebar.classList.toggle("open");
    });
}

// Navigation between pages

const pageMap = {
    dashboard: "dashboard",
    resume: "resume",
    jobs: "jobs-page",
    skills: "skills-page",
    github: "github",
    insights: "dashboard"
};

const sectionScrollTargets = {
    skills: "skills",
    insights: "insights"
};


function navigateTo(sectionName) {
    console.trace("NAVIGATION TRIGGERED:", sectionName);

    const targetId = pageMap[sectionName] || sectionName;
    const targetPage = document.getElementById(targetId);

    if (!targetPage) {
        console.error("Page not found:", targetId);
        return;
    }

    document.querySelectorAll(".page-section").forEach(section => {
        section.classList.add("hidden-section");
    });

    targetPage.classList.remove("hidden-section");

    document.querySelectorAll(".nav-link").forEach(link => {
        link.classList.remove("active");
    });

    const activeLink = document.querySelector(
        `.nav-link[data-section="${sectionName}"]`
    );

    if (activeLink) {
        activeLink.classList.add("active");
    }

    const breadcrumbTitle = document.querySelector(".breadcrumb strong");

    if (breadcrumbTitle) {
        breadcrumbTitle.textContent = activeLink
            ? activeLink.textContent.trim()
            : "Dashboard";
    }

    if (sidebar) {
        sidebar.classList.remove("open");
    }

    const scrollTargetId = sectionScrollTargets[sectionName];

    if (scrollTargetId) {
        document.getElementById(scrollTargetId)?.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    } else {
        window.scrollTo({ top: 0, behavior: "instant" });
    }
}



// Sidebar navigation
document.addEventListener("click", function(event) {
    const link = event.target.closest(".nav-link[data-section]");

    console.log("CLICK DETECTED:", {
        target: event.target,
        navLink: link,
        section: link?.dataset.section
    });

    if (!link) return;

    event.preventDefault();

    const section = link.dataset.section;

    if (section && typeof navigateTo === "function") {
        navigateTo(section);
    }
});
const originalNavigateTo = navigateTo;

navigateTo = function(sectionName) {
    console.trace("NAVIGATE FUNCTION CALLED:", sectionName);
    return originalNavigateTo(sectionName);
};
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


analyzeBtn.addEventListener("click", async function () {
    const file = resumeFile.files[0];

    if (!file) {
        showToast("Please select your resume first.");
        return;
    }

    try {
        analyzeBtn.disabled = true;
        analyzeBtn.textContent = "Analyzing...";

        let sessionId = localStorage.getItem("hiresenseAuthToken");

        if (!sessionId) {
            throw new Error("Please log in before uploading your resume.");
        }

        const formData = new FormData();
        formData.append("resume", file);

        const response = await fetch(apiUrl("/api/resume/upload"), {
            method: "POST",
            headers: {
                "X-Session-Id": sessionId
            },
            body: formData
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || data.message || "Resume analysis failed.");
        }

        const profile = data.profile || {};
        const skills = Array.isArray(profile.skills) ? profile.skills : [];
        const projects = profile.projects || "";
        const resumeText = profile.resumeText || "";

        document.getElementById("analysisResult").innerHTML = `
            <div class="resume-analysis-result">

                <h4>Resume Analysis Successful</h4>

                <p><strong>Status:</strong> Personalized search is active</p>

                <p>
                    <strong>Extracted Characters:</strong>
                    ${Number(profile.extractedCharacters || 0)}
                </p>

                <h4>Skills</h4>

                <div class="job-tags">
                    ${skills.length
                        ? skills.map(skill =>
                            `<span>${escapeHTML(skill)}</span>`
                        ).join("")
                        : "<p>No separately extracted skills available yet.</p>"
                    }
                </div>

                <h4>Experience</h4>

                <p>
                    ${profile.experienceYears != null
                        ? escapeHTML(profile.experienceYears) + " years"
                        : "Experience details are available in the extracted resume text."
                    }
                </p>

                <h4>Projects</h4>

                <p>
                    ${projects
                        ? escapeHTML(projects)
                        : "No separate project information available."
                    }
                </p>

                <details>
                    <summary>View extracted resume text</summary>
                    <pre style="white-space: pre-wrap; overflow-wrap: anywhere;">${escapeHTML(resumeText)}</pre>
                </details>

            </div>
        `;

        showToast("Resume analyzed successfully!");
        await loadResumeRecommendations(profile);
        window.updateDashboardProfileStatus("resume", true);

    } catch (error) {
        console.error(error);
        showToast(error.message || "Resume analysis failed.");
    } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.textContent = "Analyze Resume";
    }
});

// Remove uploaded resume and reset the analysis panel.
const removeResumeBtn = document.getElementById("removeResumeBtn");

removeResumeBtn.addEventListener("click", async function () {
    try {
        const sessionId = localStorage.getItem("hiresenseAuthToken");

        if (sessionId) {
            const response = await fetch(apiUrl("/api/resume"), {
                method: "DELETE",
                headers: {
                    "X-Session-Id": sessionId
                }
            });

            const data = await response.json();
            if (!response.ok || !data.success) {
                throw new Error(data.message || "Could not remove resume.");
            }
        }

        resumeFile.value = "";
        fileName.textContent = "No file selected";
        document.querySelector("#resume #analysisResult").innerHTML = "";
        window.updateDashboardProfileStatus("resume", false);

        showToast("Resume removed. Normal search is active!");

    } catch (error) {
        console.error(error);
        showToast(error.message || "Resume removal failed.");
    }
});


// 5. JOB SEARCH


// 5. JOB SEARCH - LIVE API INTEGRATION

const jobSearch = document.getElementById("jobSearch");
const locationFilter = document.getElementById("locationFilter");
const jobTypeFilter = document.getElementById("jobTypeFilter");
const experienceFilter = document.getElementById("experienceFilter");
const sourceFilter = document.getElementById("sourceFilter");

// Shared API base URL: empty for same-origin local development.
const API_BASE_URL = (window.HIRESENSE_API_BASE_URL || "").trim().replace(/\/+$/, "");
const apiUrl = path => `${API_BASE_URL}${path}`;
const API_URL = apiUrl("/api/jobs/search");

// Keep Dashboard metrics synchronized with the authenticated profile.
window.hiresenseDashboardProfile = window.hiresenseDashboardProfile || {};

function updateDashboardProfileMetrics(profile = {}, jobs = null) {
    const previous = window.hiresenseDashboardProfile || {};
    const merged = { ...previous, ...profile };
    window.hiresenseDashboardProfile = merged;

    const cleanSkills = values => [...new Set(
        (Array.isArray(values) ? values : [])
            .filter(value => typeof value === "string" && value.trim())
            .map(value => value.trim())
    )];

    const githubSkills = cleanSkills(
        merged.github_skills || merged.githubSkills
    );
    const combinedSkills = cleanSkills(
        merged.skills || [
            ...(merged.resume_skills || []),
            ...githubSkills
        ]
    );

    // Evidence strength is based on resume mentions and distinct
    // GitHub repository evidence, not estimated personal proficiency.
    const resumeText = String(
        merged.resume_text || merged.resumeText || ""
    );

    const githubEvidence = Array.isArray(
        merged.github_skill_evidence || merged.github_evidence
    ) ? (merged.github_skill_evidence || merged.github_evidence) : [];

    const normalizeEvidenceSkill = value => String(value || "")
        .toLowerCase()
        .replace(/[._-]+/g, " ")
        .replace(/\s+/g, " ")
        .trim();

    const calculateSkillEvidence = skill => {
        const normalized = normalizeEvidenceSkill(skill);
        const countSkillMentions = (source, term) => {
            const haystack = String(source || "").toLowerCase();
            const needle = String(term || "").toLowerCase();
            if (!needle) return 0;

            let count = 0;
            let position = 0;

            while ((position = haystack.indexOf(needle, position)) !== -1) {
                const before = haystack[position - 1] || "";
                const after = haystack[position + needle.length] || "";
                const isWord = char => /[a-z0-9]/i.test(char);

                if (!isWord(before) && !isWord(after)) count++;
                position += needle.length;
            }

            return count;
        };

        const matches = countSkillMentions(resumeText, skill);
        const resumeScore = Math.min(50, matches * 10);

        const repositoryStrength = new Map();

        githubEvidence.forEach(record => {
            if (
                normalizeEvidenceSkill(record.skill) !== normalized ||
                !record.repository
            ) return;

            const type = String(record.evidence_type || "").toLowerCase();
            const weight = type === "demonstrated" ? 20
                : type === "dependency" ? 12
                : type === "documented" ? 5 : 0;

            const previous = repositoryStrength.get(record.repository) || 0;
            repositoryStrength.set(
                record.repository,
                Math.max(previous, weight)
            );
        });

        const githubScore = Math.min(
            50,
            [...repositoryStrength.values()].reduce(
                (sum, weight) => sum + weight, 0
            )
        );

        return Math.min(100, resumeScore + githubScore);
    };

    const githubCount = document.getElementById("dashboardGithubSkills");
    if (githubCount) githubCount.textContent = String(githubSkills.length);

    const skillContainer = document.getElementById("dashboardDetectedSkills");
    if (skillContainer) {
        skillContainer.replaceChildren();

        if (!combinedSkills.length) {
            const message = document.createElement("p");
            message.className = "muted";
            message.textContent = "Upload your resume or analyze GitHub to detect skills.";
            skillContainer.appendChild(message);
        } else {
            combinedSkills.slice(0, 8).forEach(skill => {
                const item = document.createElement("div");
                item.className = "skill-item";

                const heading = document.createElement("div");
                const name = document.createElement("span");
                name.textContent = skill;

                const evidenceScore = calculateSkillEvidence(skill);

                const status = document.createElement("strong");
                status.textContent = `${evidenceScore}% evidence`;
                status.title = "Evidence strength from resume mentions and GitHub repositories. Not a proficiency rating.";

                heading.append(name, status);

                const track = document.createElement("div");
                track.className = "progress-track";
                track.setAttribute("role", "progressbar");
                track.setAttribute("aria-valuemin", "0");
                track.setAttribute("aria-valuemax", "100");
                track.setAttribute("aria-valuenow", String(evidenceScore));
                track.setAttribute(
                    "aria-label",
                    `${skill}: ${evidenceScore}% evidence strength`
                );

                const bar = document.createElement("div");
                bar.style.width = `${evidenceScore}%`;
                track.appendChild(bar);

                item.append(heading, track);
                skillContainer.appendChild(item);
            });
        }
    }

    if (Array.isArray(jobs)) {
        const matchingCount = document.getElementById("dashboardMatchingJobs");
        if (matchingCount) matchingCount.textContent = String(jobs.length);

        const scores = jobs
            .map(job => Number(job.ats_score ?? job.ats_details?.ats_score))
            .filter(score => Number.isFinite(score) && score >= 0 && score <= 100);

        const average = scores.length
            ? Math.round(scores.reduce((sum, score) => sum + score, 0) / scores.length)
            : null;

        const scoreText = document.getElementById("dashboardAtsScore");
        const scoreCircle = document.getElementById("dashboardAtsCircle");

        if (scoreText) scoreText.textContent = average === null ? "—" : String(average);
        if (scoreCircle) scoreCircle.style.setProperty("--score", String(average || 0));
    }
}

async function loadDashboardDatabaseStats(token) {
    if (!token) return;

    try {
        const response = await fetch(apiUrl("/api/dashboard/stats"), {
            headers: { "X-Session-Id": token }
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || "Could not load Dashboard statistics.");
        }

        const total = document.getElementById("dashboardTotalJobs");
        const eligible = document.getElementById("dashboardEligibleJobs");

        if (total) total.textContent = Number(data.totalJobs || 0).toLocaleString();
        if (eligible) eligible.textContent = Number(data.eligibleJobs || 0).toLocaleString();
    } catch (error) {
        console.error("Dashboard database statistics error:", error);
    }
}


window.updateDashboardProfileStatus = function (type, complete, celebrate = false) {
    const state = window.hiresenseDashboardProfileState || {
        resume: false,
        github: false
    };

    if (type === "resume" || type === "github") {
        state[type] = Boolean(complete);
    }

    window.hiresenseDashboardProfileState = state;

    const count = Number(state.resume) + Number(state.github);
    const onboarding = document.getElementById("dashboardOnboarding");
    const analytics = document.getElementById("dashboardAnalytics");
    const completion = document.getElementById("onboardingCompletion");

    const progressText = document.getElementById("onboardingProgressText");
    const progressFill = document.getElementById("onboardingProgressFill");
    const statusText = document.getElementById("onboardingStatusText");

    if (progressText) progressText.textContent = `${count} of 2 complete`;
    if (progressFill) progressFill.style.width = `${count * 50}%`;

    if (statusText) {
        statusText.textContent = count === 0
            ? "Complete both steps to unlock your Dashboard."
            : count === 1
                ? "One more step to unlock your complete Dashboard."
                : "Your profile is ready. Your Dashboard is unlocked.";
    }

    const resumeStatus = document.getElementById("resumeOnboardingStatus");
    const githubStatus = document.getElementById("githubOnboardingStatus");
    const resumeCard = document.getElementById("resumeOnboardingCard");
    const githubCard = document.getElementById("githubOnboardingCard");

    if (resumeStatus) {
        resumeStatus.textContent = state.resume ? "Completed" : "Not completed";
        resumeStatus.className = state.resume ? "onboarding-complete" : "onboarding-pending";
    }

    if (githubStatus) {
        githubStatus.textContent = state.github ? "Completed" : "Not completed";
        githubStatus.className = state.github ? "onboarding-complete" : "onboarding-pending";
    }

    if (resumeCard) resumeCard.classList.toggle("is-complete", state.resume);
    if (githubCard) githubCard.classList.toggle("is-complete", state.github);

    const ready = state.resume && state.github;

    if (ready && celebrate && onboarding && analytics && completion) {
        clearTimeout(window.hiresenseCompletionTimer);

        onboarding.hidden = false;
        onboarding.classList.add("is-showing-completion");
        completion.hidden = false;
        analytics.hidden = true;

        window.hiresenseCompletionTimer = setTimeout(() => {
            completion.hidden = true;
            onboarding.hidden = true;
            onboarding.classList.remove("is-showing-completion");
            analytics.hidden = false;
        }, 2500);

    } else {
        if (completion) completion.hidden = true;
        if (onboarding) onboarding.hidden = ready;
        if (analytics) analytics.hidden = !ready;
    }
};

window.updateDashboardProfileStatus();


function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function displayJobs(jobList, containerId = "allJobs", personalized = false) {

    const container = document.getElementById(containerId);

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

        const hasPersonalizedScore =
            personalized &&
            job.final_score !== undefined &&
            job.final_score !== null &&
            Number.isFinite(Number(job.final_score));

        const score = Number(
            hasPersonalizedScore ? job.final_score : job.hybrid_score || 0
        ).toFixed(2);

        const scoreLabel = hasPersonalizedScore
            ? "Personalised Match Score"
            : "Hybrid Score";

        const skills = [
            ...new Map(
                String(job.Skills || job.Keywords || "")
                    .split(/[,;|]+/)
                    .map(skill => skill.trim().replace(/\s+/g, " "))
                    .filter(Boolean)
                    .map(skill => [
                        skill.toLowerCase().replace(/[^a-z0-9+#]/g, ""),
                        skill
                    ])
            ).values()
        ];

        // ATS information from the existing backend
        const atsDetails = job.ats_details || {};
        const atsScore = job.ats_score ?? atsDetails.ats_score;

        const matchedSkills = Array.isArray(atsDetails.matched_skills)
            ? atsDetails.matched_skills
            : [];

        const missingSkills = Array.isArray(atsDetails.missing_skills)
            ? atsDetails.missing_skills
            : [];

        const atsSection =
            atsScore !== undefined && atsScore !== null
                ? `
                    <div class="ats-details">
                        <h5>ATS Match: ${Number(atsScore).toFixed(1)}%</h5>

                        <p>
                            <strong>Matched Skills:</strong>
                            ${matchedSkills.length
                                ? matchedSkills.map(skill =>
                                    escapeHTML(skill)
                                ).join(", ")
                                : "None identified"}
                        </p>

                        <p>
                            <strong>Missing Skills:</strong>
                            ${missingSkills.length
                                ? missingSkills.map(skill =>
                                    escapeHTML(skill)
                                ).join(", ")
                                : "None identified"}
                        </p>
                    </div>
                `
                : "";

        const recommendationReasons = Array.isArray(job.recommendation_reasons)
            ? job.recommendation_reasons
            : [];

        const recommendationExplanationSection =
            personalized && recommendationReasons.length
                ? `
                    <div class="recommendation-explanation">
                        <strong>Why this is recommended</strong>
                        <ul>
                            ${recommendationReasons.map(reason =>
                                `<li>${escapeHTML(reason)}</li>`
                            ).join("")}
                        </ul>
                    </div>
                `
                : "";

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

                    ${atsSection}

                    ${recommendationExplanationSection}

                    ${applicationURL
                        ? `<a href="${applicationURL}" target="_blank"
                             rel="noopener noreferrer">View Opportunity ↗</a>`
                        : ""
                    }

                </div>

                <div class="job-score">
                    <strong>${score}</strong>
                    <small>${scoreLabel}</small>
                </div>

            </div>
        `;

    }).join("");
}

// Automatically recommend jobs using the uploaded resume.
async function loadResumeRecommendations(profile) {
    const container = document.getElementById("resumeRecommendations");

    const sessionId = localStorage.getItem("hiresenseAuthToken");

    if (!sessionId) {
        container.innerHTML =
            '<p class="muted">Session not found. Please upload your resume again.</p>';
        return;
    }

    const skills = Array.isArray(profile.skills)
        ? profile.skills.filter(skill =>
            typeof skill === "string" && skill.trim()
        )
        : [];

    let query = skills.slice(0, 10).join(" ");

    if (!query) {
        query = (profile.resumeText || "").slice(0, 300).trim();
    }

    if (!query) {
        container.innerHTML =
            '<p class="muted">Not enough resume information to generate recommendations.</p>';
        return;
    }

    container.innerHTML =
        '<p class="muted">Finding jobs and internships matching your resume...</p>';

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Session-Id": sessionId
            },
            body: JSON.stringify({
                query: query,
                top_k: 20,
                location: null,
                job_type: null,
                experience_level: null,
                source: null,
                require_application_url: true,
                exclude_kaggle: true
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Could not load recommendations.");
        }

        displayJobs(data.jobs || [], "resumeRecommendations", data.personalized === true);
        updateDashboardProfileMetrics({
            resume_skills: skills,
            resume_text: profile.resumeText || profile.resume_text || "",
            skills: [
                ...new Set([
                    ...(window.hiresenseDashboardProfile?.github_skills || []),
                    ...skills
                ])
            ]
        }, data.jobs || []);

        // Display the top three personalized results on the Dashboard.
        const dashboardJobs = document.getElementById("dashboardJobRecommendations");
        if (dashboardJobs) {
            displayJobs(
                (data.jobs || []).slice(0, 3),
                "dashboardJobRecommendations",
                data.personalized === true
            );
        }

        console.log(
            "RESUME RECOMMENDATIONS LOADED:",
            data.jobs?.length || 0
        );

    } catch (error) {
        console.error("Resume recommendation error:", error);

        container.innerHTML =
            `<p class="muted">${escapeHTML(error.message)}</p>`;
    }
}

async function searchJobs(query) {
    console.log("JOB SEARCH STARTED:", query);
    console.log("CURRENT PAGE:", window.location.hash);
    const container = document.getElementById("allJobs");

    if (!query.trim()) {
        container.innerHTML =
            '<p class="muted">Enter a job title or skill to find opportunities.</p>';
        return;
    }

    container.innerHTML =
        '<p class="muted">Searching live opportunities...</p>';

    try {
        const payload = {
            query: query.trim(),
            location: locationFilter.value.trim() || null,
            job_type: jobTypeFilter.value || null,
            experience_level: experienceFilter.value || null,
            source: sourceFilter.value || null,
            top_k: 20,
            require_application_url: true
        };

        console.log("ACTUAL SEARCH PAYLOAD:", payload);
        const response = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Session-Id": localStorage.getItem("hiresenseAuthToken") || ""
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || `API error: ${response.status}`);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || "Job search failed");
        }

        displayJobs(data.jobs || []);

    } catch (error) {
        console.error("HireSense job search error:", error);

        container.innerHTML =
            `<p class="muted">${error.message}</p>`;
    }
}





// Search whenever the user types
let searchTimeout;

jobSearch.addEventListener("input", function (event) {
    event.stopPropagation();

    clearTimeout(searchTimeout);

    const query = this.value.trim();

    searchTimeout = setTimeout(() => {
        searchJobs(query);
    }, 400);
});
// Re-run job search whenever a filter changes
[locationFilter, jobTypeFilter, experienceFilter, sourceFilter]
    .forEach(filter => {
        filter.addEventListener("change", () => {
            const query = jobSearch.value.trim();

            if (query) {
                searchJobs(query);
            }
        });
    });

// 6. GITHUB PROFILE ANALYSIS


const githubAnalyze = document.getElementById("githubAnalyze");
const githubResult = document.getElementById("githubResult");

if (githubAnalyze && githubResult) {
    githubAnalyze.addEventListener("click", async function () {
        const githubUrl = document.getElementById("githubUrl").value.trim();

        // Validate GitHub profile URL
        let githubUsername = "";

        try {
            const parsedUrl = new URL(
                githubUrl.startsWith("http")
                    ? githubUrl
                    : "https://" + githubUrl
            );

            if (
                !["github.com", "www.github.com"].includes(parsedUrl.hostname) ||
                !/^\/[A-Za-z0-9-]+\/?$/.test(parsedUrl.pathname)
            ) {
                throw new Error("Invalid GitHub profile URL.");
            }

            githubUsername = parsedUrl.pathname.replaceAll("/", "");
        } catch {
            showToast("Enter a valid URL, e.g. https://github.com/octocat");
            return;
        }

        const validGithubUrl = "https://github.com/" + githubUsername;
        const originalText = githubAnalyze.innerHTML;

        githubAnalyze.disabled = true;
        githubAnalyze.innerHTML =
            '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';

        try {
            // Use the authenticated account token.
            const sessionId = localStorage.getItem("hiresenseAuthToken");

            if (!sessionId) {
                throw new Error("Please log in before analyzing GitHub.");
            }

            // Send request to backend
            const response = await fetch(
                apiUrl("/api/github/analyze"),
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-Session-Id": sessionId
                    },
                    body: JSON.stringify({
                        github_url: validGithubUrl
                    })
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(result.error || "GitHub analysis failed.");
            }

            const profile = result.profile;
            githubResult.replaceChildren();

            const heading = document.createElement("h3");
            heading.textContent = profile.name || profile.username;
            githubResult.appendChild(heading);

            const username = document.createElement("p");
            username.textContent = "GitHub: " + profile.username;
            githubResult.appendChild(username);

            const bio = document.createElement("p");
            bio.textContent = profile.bio || "No public bio available.";
            githubResult.appendChild(bio);

            const stats = document.createElement("p");
            stats.textContent =
                `Public repositories: ${profile.publicRepos} | Followers: ${profile.followers}`;
            githubResult.appendChild(stats);

            const skillsHeading = document.createElement("h3");
            skillsHeading.textContent = "Detected GitHub Skills";
            githubResult.appendChild(skillsHeading);

            const skillsList = document.createElement("ul");

            (profile.githubSkills || []).forEach(skill => {
                const item = document.createElement("li");
                item.textContent = skill;
                skillsList.appendChild(item);
            });

            if (!profile.githubSkills?.length) {
                const item = document.createElement("li");
                item.textContent = "No skills detected.";
                skillsList.appendChild(item);
            }

            githubResult.appendChild(skillsList);

            const repoHeading = document.createElement("h3");
            repoHeading.textContent = "Recent Repositories";
            githubResult.appendChild(repoHeading);

            const repoList = document.createElement("ul");

            (profile.repositories || []).forEach(repo => {
                const item = document.createElement("li");
                item.textContent =
                    `${repo.name} (${repo.language || "Language not specified"}) - ${repo.description || "No description"}`;
                repoList.appendChild(item);
            });

            githubResult.appendChild(repoList);

            updateDashboardProfileMetrics({
                github_skills: profile.githubSkills || [],
                github_evidence: profile.githubEvidence || [],
                github_skill_evidence: profile.githubEvidence || [],
                skills: [
                    ...new Set([
                        ...(window.hiresenseDashboardProfile?.resume_skills || []),
                        ...(profile.githubSkills || [])
                    ])
                ]
            });

            window.updateDashboardProfileStatus("github", true, true);
            showToast("GitHub profile analyzed successfully.");

        } catch (error) {
            console.error("GitHub analysis error:", error);
            showToast(error.message || "GitHub analysis failed.");

        } finally {
            githubAnalyze.disabled = false;
            githubAnalyze.innerHTML = originalText;
        }
    });
}

// 6. SKILL GAP ANALYSIS

function normalizeSkill(skill) {
    return String(skill || "")
        .toLowerCase()
        .trim()
        .replace(/[._-]+/g, " ")
        .replace(/\s+/g, " ");
}

function getJobSkills(job) {
    const rawSkills = job.Skills || "";

    return [...new Set(
        String(rawSkills)
            .split(/[,;|]+/)
            .map(skill => skill.trim())
            .filter(Boolean)
    )];
}

async function analyzeSkillGaps() {
    const button = document.getElementById("analyzeSkillGapBtn");
    const mode = document.getElementById("skillGapMode").value;
    const target = document.getElementById("skillGapTarget").value.trim();
    const sessionId = localStorage.getItem("hiresenseAuthToken");

    const coverageContainer = document.querySelector(
        "#skillGapResults .panel"
    );
    const matchedContainer = document.getElementById("matchedSkills");
    const missingContainer = document.getElementById("missingSkills");
    const roadmapContainer = document.getElementById("skillLearningRoadmap");

    if (!sessionId) {
        coverageContainer.textContent =
            "Session not found. Please upload your resume again.";
        return;
    }

    if (mode === "specific" && !target) {
        coverageContainer.textContent =
            "Enter a job title or career role first.";
        return;
    }

    button.disabled = true;
    button.textContent = "Analyzing skill gaps...";

    coverageContainer.textContent = "Analyzing your profile and job requirements...";
    matchedContainer.replaceChildren();
    missingContainer.replaceChildren();
    roadmapContainer.replaceChildren();

    try {
        const profileResponse = await fetch(
            apiUrl("/api/profile"),
            {
                headers: {
                    "X-Session-Id": sessionId
                }
            }
        );

        const profileData = await profileResponse.json();

        if (!profileResponse.ok || !profileData.profileExists) {
            throw new Error("Upload your resume or analyze GitHub before continuing.");
        }

        const profile = profileData.profile;
        const candidateSkills = [
            ...(profile.resume_skills || []),
            ...(profile.github_skills || [])
        ];

        const candidateSkillMap = new Map();

        candidateSkills.forEach(skill => {
            const key = normalizeSkill(skill);
            if (key && !candidateSkillMap.has(key)) {
                candidateSkillMap.set(key, skill.trim());
            }
        });

        const query = mode === "specific"
            ? target
            : [...candidateSkillMap.values()].slice(0, 10).join(" ");

        if (!query) {
            throw new Error("No candidate skills found. Upload your resume first.");
        }

        const jobsResponse = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Session-Id": sessionId
            },
            body: JSON.stringify({
                query,
                top_k: 20,
                location: null,
                job_type: null,
                experience_level: null,
                source: null,
                require_application_url: true
            })
        });

        const jobsData = await jobsResponse.json();

        if (!jobsResponse.ok || !jobsData.success) {
            throw new Error(jobsData.error || "Could not retrieve job requirements.");
        }

        const jobs = jobsData.jobs || [];

        if (!jobs.length) {
            throw new Error("No matching jobs found for this analysis.");
        }

        const skillFrequency = new Map();

        jobs.forEach(job => {
            getJobSkills(job).forEach(skill => {
                const key = normalizeSkill(skill);
                if (!key) return;

                if (!skillFrequency.has(key)) {
                    skillFrequency.set(key, {
                        name: skill,
                        count: 0
                    });
                }

                skillFrequency.get(key).count++;
            });
        });
        const candidateHasSkill = key => {
            if (candidateSkillMap.has(key)) {
                return true;
            }

            if (key === "sql") {
                return (
                    candidateSkillMap.has("mysql") ||
                    candidateSkillMap.has("oracle sql")
                );
            }

            return false;
        };
        const requiredSkills = [...skillFrequency.entries()];
        const matched = requiredSkills.filter(
            ([key]) => candidateHasSkill(key)
        );
        const missing = requiredSkills
            .filter(([key]) => !candidateHasSkill(key))
            .sort((a, b) => b[1].count - a[1].count);

        const coverage = requiredSkills.length
            ? Math.round((matched.length / requiredSkills.length) * 100)
            : 0;

        const coverageHeading = document.createElement("h3");
        coverageHeading.textContent = "Overall Skill Coverage";

        const coverageText = document.createElement("p");
        coverageText.textContent =
            `${coverage}% — ${matched.length} of ${requiredSkills.length} required skills matched across ${jobs.length} jobs.`;

        const sourceText = document.createElement("p");
        sourceText.className = "muted";
        sourceText.textContent = mode === "recommended"
            ? "Compared against jobs recommended from your profile."
            : `Compared against job results for: ${target}`;

        coverageContainer.replaceChildren(
            coverageHeading,
            coverageText,
            sourceText
        );

        const candidateHeading = document.createElement("h4");
        candidateHeading.textContent = "Your Profile Skills";

        const candidateList = document.createElement("ul");

        candidateSkillMap.forEach(skill => {
            const item = document.createElement("li");
            item.textContent = skill;
            candidateList.appendChild(item);
        });

        matchedContainer.replaceChildren(
            candidateHeading,
            candidateList
        );

        const matchedHeading = document.createElement("h4");
        matchedHeading.textContent = "Required Skills You Already Have";

        const matchedList = document.createElement("ul");

        matched.forEach(([, detail]) => {
            const item = document.createElement("li");
            item.textContent = `${detail.name} — found in ${detail.count} job(s)`;
            matchedList.appendChild(item);
        });

        if (!matched.length) {
            matchedList.textContent = "No matching required skills found yet.";
        }

        matchedContainer.appendChild(matchedHeading);
        matchedContainer.appendChild(matchedList);

        const missingList = document.createElement("ul");

        missing.forEach(([, detail]) => {
            const item = document.createElement("li");
            item.textContent =
                `${detail.name} — required by ${detail.count} job(s)`;
            missingList.appendChild(item);
        });

        if (!missing.length) {
            missingList.textContent = "No missing skills identified.";
        }

        missingContainer.replaceChildren(missingList);

        const roadmap = document.createElement("ol");

        missing.forEach(([, detail]) => {
            const item = document.createElement("li");
            item.textContent =
                `Learn ${detail.name} (priority: ${detail.count} matching jobs).`;
            roadmap.appendChild(item);
        });

        if (!missing.length) {
            roadmap.textContent =
                "Your current skills cover all identified requirements.";
        }

        roadmapContainer.replaceChildren(roadmap);

    } catch (error) {
        console.error("Skill gap analysis error:", error);
        coverageContainer.textContent = error.message;
    } finally {
        button.disabled = false;
        button.textContent = "Analyze Skill Gaps";
    }
}

document.getElementById("analyzeSkillGapBtn")?.addEventListener(
    "click",
    analyzeSkillGaps
);

document.getElementById("skillGapMode")?.addEventListener(
    "change",
    event => {
        const targetContainer = document.getElementById(
            "skillGapTargetContainer"
        );

        targetContainer.classList.toggle(
            "hidden-section",
            event.target.value !== "specific"
        );
    }
);

// 7. SIMPLE SCROLL REVEAL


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



// HIRESENSE GEMINI CAREER CHAT
(() => {
    const form = document.getElementById("careerChatForm");
    const input = document.getElementById("careerChatInput");
    const sendButton = document.getElementById("careerChatSend");
    const messages = document.getElementById("careerChatMessages");
    const status = document.getElementById("careerChatStatus");

    if (!form || !input || !sendButton || !messages || !status) return;

    const history = [];

    function addChatMessage(role, content) {
        const message = document.createElement("div");
        message.className = `career-chat-message ${role}`;
        message.textContent = content;
        messages.appendChild(message);
        messages.scrollTop = messages.scrollHeight;
    }

    function getCareerSession() {
        const sessionId = localStorage.getItem("hiresenseAuthToken");

        if (!sessionId) {
            throw new Error("Please log in to use Career AI.");
        }

        return sessionId;
    }

    form.addEventListener("submit", async event => {
        event.preventDefault();

        const message = input.value.trim();
        if (!message || sendButton.disabled) return;

        addChatMessage("user", message);
        history.push({ role: "user", content: message });

        input.value = "";
        sendButton.disabled = true;
        sendButton.innerHTML = 'Thinking... <i class="fa-solid fa-spinner fa-spin"></i>';
        status.textContent = "Gemini is preparing your personalized answer...";

        try {
            let sessionId = await getCareerSession();

            const sendCareerRequest = () => fetch(
                apiUrl("/api/career-assistant"),
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-Session-Id": sessionId
                    },
                    body: JSON.stringify({
                        message,
                        history: history.slice(0, -1)
                    })
                }
            );

            let response = await sendCareerRequest();

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.error || "Gemini could not answer. Please try again.");
            }

            const answer = String(data.answer || "").trim();

            if (!answer) {
                throw new Error("Gemini returned an empty answer.");
            }

            addChatMessage("assistant", answer);
            history.push({ role: "assistant", content: answer });
            status.textContent = `Answered by ${data.model || "Gemini"}.`;

        } catch (error) {
            console.error("Career assistant error:", error);
            addChatMessage("assistant", `Sorry, I couldn't complete that request. ${error.message}`);
            status.textContent = "Please check that the HireSense backend is running.";
        } finally {
            sendButton.disabled = false;
            sendButton.innerHTML = 'Ask Career AI <i class="fa-solid fa-paper-plane"></i>';
            input.focus();
        }
    });

    input.addEventListener("keydown", event => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            form.requestSubmit();
        }
    });
})();


// HIRESENSE EMAIL/PASSWORD AUTHENTICATION
(() => {
    const API = API_BASE_URL;
    const TOKEN_KEY = "hiresenseAuthToken";

    const authScreen = document.getElementById("authScreen");
    const app = document.querySelector(".app");
    const form = document.getElementById("authForm");
    const title = document.getElementById("authTitle");
    const subtitle = document.getElementById("authSubtitle");
    const submit = document.getElementById("authSubmit");
    const switchButton = document.getElementById("authSwitch");
    const switchText = document.getElementById("authSwitchText");
    const errorBox = document.getElementById("authError");
    const emailInput = document.getElementById("authEmail");
    const passwordInput = document.getElementById("authPassword");

    if (!authScreen || !app || !form) return;

    let signupMode = false;

    function showDashboard(user) {
        window.updateDashboardProfileStatus("resume", false);
        window.updateDashboardProfileStatus("github", false);
        authScreen.style.display = "none";
        app.style.display = "block";

        const profileName = document.querySelector(".user-profile strong");
        const profileEmail = document.querySelector(".user-profile small");

        if (profileName) {
            profileName.textContent = user?.email?.split("@")[0] || "Candidate";
        }

        if (profileEmail) {
            profileEmail.textContent = user?.email || "Candidate Account";
        }
    }

    function showAuthError(message) {
        errorBox.textContent = message;
    }

    async function validateSession(token) {
        const response = await fetch(`${API}/api/auth/me`, {
            headers: { "X-Session-Id": token }
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Your session has expired.");
        }

        return data.user;
    }


    async function restoreUserProfile(token) {
        try {
            await loadDashboardDatabaseStats(token);

            const response = await fetch(`${API}/api/profile`, {
                headers: { "X-Session-Id": token }
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Could not restore your profile.");
            }

            if (!data.profileExists || !data.profile) {
                window.updateDashboardProfileStatus("resume", false);
                window.updateDashboardProfileStatus("github", false);
                showToast("Welcome! Start by uploading your resume and analyzing GitHub.");
                return;
            }

            const saved = data.profile;
            updateDashboardProfileMetrics(saved);

            // Restore resume analysis.
            const resumeText = saved.resume_text || "";
            const resumeSkills = saved.resume_skills || [];
            const allSkills = saved.skills || resumeSkills;
            const projects = saved.project_text || "";

            if (resumeText || resumeSkills.length) {
                const analysisResult = document.getElementById("analysisResult");

                if (analysisResult) {
                    analysisResult.innerHTML = `
                        <div class="resume-analysis-result">
                            <h4>Resume Analysis Successful</h4>
                            <p><strong>Status:</strong> Saved profile restored</p>
                            <p><strong>Extracted Characters:</strong> ${resumeText.length}</p>
                            <h4>Skills</h4>
                            <div class="job-tags">
                                ${resumeSkills.length
                                    ? resumeSkills.map(skill => `<span>${escapeHTML(skill)}</span>`).join("")
                                    : "<p>No separately extracted skills available yet.</p>"}
                            </div>
                            <h4>Experience</h4>
                            <p>${saved.experience_years != null
                                ? escapeHTML(saved.experience_years) + " years"
                                : "Experience details are available in the extracted resume text."}</p>
                            <h4>Projects</h4>
                            <p>${projects
                                ? escapeHTML(projects)
                                : "No separate project information available."}</p>
                            <details>
                                <summary>View extracted resume text</summary>
                                <pre style="white-space:pre-wrap;overflow-wrap:anywhere;">${escapeHTML(resumeText)}</pre>
                            </details>
                        </div>
                    `;
                }

                await loadResumeRecommendations({
                    skills: allSkills,
                    resumeText
                });
            }

            // Restore GitHub analysis.
            if (saved.github_username) {
                const githubResult = document.getElementById("githubResult");

                if (githubResult) {
                    githubResult.replaceChildren();

                    const addText = (tag, value) => {
                        const element = document.createElement(tag);
                        element.textContent = value;
                        githubResult.appendChild(element);
                    };

                    addText("h3", saved.github_name || saved.github_username);
                    addText("p", "GitHub: " + saved.github_username);
                    addText("p", saved.github_bio || "No public bio available.");
                    addText(
                        "p",
                        `Public repositories: ${saved.github_public_repos ?? 0} | Followers: ${saved.github_followers ?? 0}`
                    );

                    addText("h3", "Detected GitHub Skills");

                    const skillsList = document.createElement("ul");
                    (saved.github_skills || []).forEach(skill => {
                        const item = document.createElement("li");
                        item.textContent = skill;
                        skillsList.appendChild(item);
                    });

                    if (!saved.github_skills?.length) {
                        const item = document.createElement("li");
                        item.textContent = "No skills detected.";
                        skillsList.appendChild(item);
                    }

                    githubResult.appendChild(skillsList);
                    addText("h3", "Recent Repositories");

                    const repoList = document.createElement("ul");
                    (saved.github_repositories || []).forEach(repo => {
                        const item = document.createElement("li");
                        item.textContent =
                            `${repo.name} (${repo.language || "Language not specified"}) - ${repo.description || "No description"}`;
                        repoList.appendChild(item);
                    });

                    githubResult.appendChild(repoList);
                }
            }

            window.updateDashboardProfileStatus(
                "resume", Boolean(resumeText || resumeSkills.length)
            );
            window.updateDashboardProfileStatus(
                "github", Boolean(saved.github_username)
            );
            console.log("HireSense saved profile restored successfully.");
        } catch (error) {
            console.error("Profile restoration error:", error);
            showToast("Your account is logged in, but your saved profile could not be restored.");
        }
    }


    const forgotButton = document.getElementById("forgotPasswordBtn");
    const forgotForm = document.getElementById("forgotPasswordForm");
    const resetForm = document.getElementById("resetPasswordForm");
    const forgotEmail = document.getElementById("forgotEmail");
    const forgotMessage = document.getElementById("forgotMessage");
    const resetMessage = document.getElementById("resetMessage");
    const forgotSubmit = document.getElementById("forgotSubmit");
    const resetSubmit = document.getElementById("resetSubmit");
    const backToLogin = document.getElementById("backToLoginFromForgot");
    const authSwitch = document.querySelector(".auth-switch");
    const resetToken = new URLSearchParams(window.location.search).get("resetToken");

    function showLoginScreen() {
        form.style.display = "";
        forgotForm.style.display = "none";
        resetForm.style.display = "none";
        authSwitch.style.display = "";
        forgotButton.hidden = signupMode;
        title.innerHTML = 'Welcome <span class="red">Back.</span>';
        subtitle.textContent = "Sign in to continue your career journey.";
        errorBox.textContent = "";
    }

    forgotButton.addEventListener("click", () => {
        forgotEmail.value = emailInput.value.trim();
        form.style.display = "none";
        resetForm.style.display = "none";
        forgotForm.style.display = "";
        authSwitch.style.display = "none";
        title.textContent = "Reset Your Password.";
        subtitle.textContent = "We'll send you a secure password reset link.";
        forgotMessage.textContent = "";
    });

    backToLogin.addEventListener("click", showLoginScreen);

    forgotForm.addEventListener("submit", async event => {
        event.preventDefault();
        forgotMessage.textContent = "";
        forgotSubmit.disabled = true;
        forgotSubmit.textContent = "Sending...";

        try {
            const response = await fetch(`${API}/api/auth/forgot-password`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: forgotEmail.value.trim() })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.error || "Could not process your request.");
            }

            forgotMessage.textContent = data.message;
        } catch (error) {
            forgotMessage.textContent = error.message;
        } finally {
            forgotSubmit.disabled = false;
            forgotSubmit.innerHTML = 'Send Reset Link <i class="fa-solid fa-arrow-right"></i>';
        }
    });

    resetForm.addEventListener("submit", async event => {
        event.preventDefault();
        resetMessage.textContent = "";

        const password = document.getElementById("resetPassword").value;
        const confirmation = document.getElementById("resetPasswordConfirm").value;

        if (password !== confirmation) {
            resetMessage.textContent = "Passwords do not match.";
            return;
        }

        resetSubmit.disabled = true;
        resetSubmit.textContent = "Updating Password...";

        try {
            const response = await fetch(`${API}/api/auth/reset-password`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token: resetToken, password })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.error || "Could not reset your password.");
            }

            localStorage.removeItem(TOKEN_KEY);
            resetForm.reset();
            history.replaceState({}, document.title, window.location.pathname);

            showLoginScreen();
            showAuthError("Password reset successfully. Please sign in with your new password.");
        } catch (error) {
            resetMessage.textContent = error.message;
        } finally {
            resetSubmit.disabled = false;
            resetSubmit.innerHTML = 'Update Password <i class="fa-solid fa-arrow-right"></i>';
        }
    });

    if (resetToken) {
        form.style.display = "none";
        forgotForm.style.display = "none";
        resetForm.style.display = "";
        authSwitch.style.display = "none";
        title.textContent = "Choose a New Password.";
        subtitle.textContent = "Enter and confirm your new password.";
    }

    switchButton.addEventListener("click", () => {
        signupMode = !signupMode;
        errorBox.textContent = "";

        title.innerHTML = signupMode
            ? 'Create Your <span class="red">Account.</span>'
            : 'Welcome <span class="red">Back.</span>';

        subtitle.textContent = signupMode
            ? "Create an account to start your career journey."
            : "Sign in to continue your career journey.";

        submit.innerHTML = signupMode
            ? 'Create Account <i class="fa-solid fa-arrow-right"></i>'
            : 'Sign In <i class="fa-solid fa-arrow-right"></i>';

        switchText.textContent = signupMode
            ? "Already have an account?"
            : "New to HireSense?";

        switchButton.textContent = signupMode
            ? "Sign in"
            : "Create an account";

        passwordInput.autocomplete = signupMode
            ? "new-password"
            : "current-password";
    });

    form.addEventListener("submit", async event => {
        event.preventDefault();
        errorBox.textContent = "";

        const email = emailInput.value.trim();
        const password = passwordInput.value;

        submit.disabled = true;
        submit.textContent = signupMode ? "Creating account..." : "Signing in...";

        try {
            const endpoint = signupMode ? "signup" : "login";

            const response = await fetch(`${API}/api/auth/${endpoint}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password })
            });

            const data = await response.json();

            if (!response.ok || !data.success || !data.sessionId) {
                throw new Error(data.error || "Authentication failed.");
            }

            localStorage.setItem(TOKEN_KEY, data.sessionId);

            const user = await validateSession(data.sessionId);
            showDashboard(user);
            await restoreUserProfile(localStorage.getItem(TOKEN_KEY));

            form.reset();

            if (typeof showToast === "function") {
                showToast(signupMode ? "Account created successfully!" : "Welcome back!");
            }

        } catch (error) {
            console.error("HireSense authentication error:", error);
            showAuthError(error.message);
            localStorage.removeItem(TOKEN_KEY);
        } finally {
            submit.disabled = false;
            submit.innerHTML = signupMode
                ? 'Create Account <i class="fa-solid fa-arrow-right"></i>'
                : 'Sign In <i class="fa-solid fa-arrow-right"></i>';
        }
    });

    async function initializeAuthentication() {
        const token = localStorage.getItem(TOKEN_KEY);

        if (!token) return;

        try {
            const user = await validateSession(token);
            showDashboard(user);
            await restoreUserProfile(localStorage.getItem(TOKEN_KEY));
        } catch (error) {
            console.warn("Stored HireSense session is invalid:", error.message);
            localStorage.removeItem(TOKEN_KEY);
        }
    }

    if (!resetToken) initializeAuthentication();
})();


// HIRESENSE LOGOUT
(() => {
    const button = document.getElementById("logoutBtn");
    if (!button) return;

    button.addEventListener("click", async () => {
        const token = localStorage.getItem("hiresenseAuthToken");

        button.disabled = true;

        try {
            if (token) {
                await fetch(apiUrl("/api/auth/logout"), {
                    method: "POST",
                    headers: { "X-Session-Id": token }
                });
            }
        } catch (error) {
            console.error("Logout request failed:", error);
        } finally {
            localStorage.removeItem("hiresenseAuthToken");
            window.location.reload();
        }
    });
})();
