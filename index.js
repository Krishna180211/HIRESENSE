
require("dotenv").config();

const express = require("express");
const { spawn } = require("child_process");
const multer = require("multer");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { randomUUID, createHash } = require("crypto");
const { router: authRouter, requireAuth, pool: authPool } = require("./auth");

const app = express();

// Allow the local frontend to call the API during development.
app.use((req, res, next) => {
    const allowedOrigins = [
        "http://127.0.0.1:5501",
        "http://localhost:5501"
    ];

    const origin = req.headers.origin;

    if (allowedOrigins.includes(origin)) {
        res.setHeader("Access-Control-Allow-Origin", origin);
        res.setHeader("Vary", "Origin");
        res.setHeader(
            "Access-Control-Allow-Headers",
            "Content-Type, X-Session-ID"
        );
        res.setHeader(
            "Access-Control-Allow-Methods",
            "GET, POST, OPTIONS"
        );
    }

    if (req.method === "OPTIONS") {
        return res.sendStatus(204);
    }

    next();
});

const PORT = process.env.PORT || 3000;

const sessions = new Map();
const candidateProfiles = new Map();
const SESSION_TTL = 2 * 60 * 60 * 1000;


// Persistent Python worker for job searches.
let jobSearchWorker = null;
let jobSearchOutputBuffer = "";
let jobSearchActiveRequest = null;
let jobSearchQueue = Promise.resolve();

function startJobSearchWorker() {
    if (
        jobSearchWorker &&
        jobSearchWorker.exitCode === null &&
        jobSearchWorker.signalCode === null
    ) {
        return jobSearchWorker;
    }

    const pythonPath =
        process.env.PYTHON_PATH ||
        path.join(__dirname, "venv", "bin", "python");

    const worker = spawn(
        pythonPath,
        ["hiresense_api_bridge.py"],
        { cwd: __dirname }
    );

    jobSearchWorker = worker;
    jobSearchOutputBuffer = "";

    worker.stdout.on("data", data => {
        console.log(`[Job search debug] Python stdout received: ${data.length} bytes`);
        jobSearchOutputBuffer += data.toString();

        const lines = jobSearchOutputBuffer.split("\n");
        jobSearchOutputBuffer = lines.pop();

        for (const line of lines) {
            if (!line.trim()) continue;

            let result;

            try {
                result = JSON.parse(line);
            } catch {
                finishJobSearchRequest(
                    new Error("Invalid response from Python worker.")
                );
                worker.kill();
                return;
            }

            console.log(
                `[Job search debug] Worker JSON parsed; jobs=${Array.isArray(result.jobs) ? result.jobs.length : "invalid"}`
            );

            if (result.error) {
                finishJobSearchRequest(new Error(result.error));
            } else {
                finishJobSearchRequest(null, result);
            }
        }
    });

    worker.stderr.on("data", data => {
        process.stderr.write(`[Python worker] ${data}`);
    });

    worker.on("error", error => {
        if (jobSearchWorker === worker) {
            jobSearchWorker = null;
        }
        finishJobSearchRequest(error);
    });

    worker.on("close", code => {
        if (jobSearchWorker === worker) {
            jobSearchWorker = null;
            jobSearchOutputBuffer = "";
        }

        finishJobSearchRequest(
            new Error(`Python worker exited unexpectedly (code ${code}).`)
        );
    });

    console.log("HireSense Python job-search worker started.");

    return worker;
}

function finishJobSearchRequest(error, result) {
    const active = jobSearchActiveRequest;

    if (!active) return;

    if (active.timer) clearTimeout(active.timer);
    jobSearchActiveRequest = null;

    if (error) {
        active.reject(error);
    } else {
        active.resolve(result);
    }
}

let vectorInitializationPromise = null;

function initializeVectorIndex() {
    return new Promise((resolve, reject) => {
        const pythonPath =
            process.env.PYTHON_PATH ||
            path.join(__dirname, "venv", "bin", "python");

        console.log("Starting one-time vector index synchronization...");

        const syncProcess = spawn(
            pythonPath,
            ["sync_job_indexes.py"],
            { cwd: __dirname, env: { ...process.env, PYTHONUNBUFFERED: "1" } }
        );

        syncProcess.stdout.on("data", data => {
            process.stdout.write(`[Vector sync] ${data}`);
        });

        syncProcess.stderr.on("data", data => {
            process.stderr.write(`[Vector sync] ${data}`);
        });

        syncProcess.on("error", error => {
            reject(error);
        });

        syncProcess.on("close", code => {
            if (code === 0) {
                console.log("Vector index synchronization completed.");
                resolve();
            } else {
                reject(
                    new Error(
                        `Vector index synchronization exited with code ${code}.`
                    )
                );
            }
        });
    });
}

function runJobSearchWorker(request) {
    console.log("[Job search debug] Worker task queued.");

    const task = jobSearchQueue.then(async () => {
        console.log("[Job search debug] Worker queue task started.");
        if (process.env.NODE_ENV !== "production") {
            if (!vectorInitializationPromise) {
                throw new Error("Vector index initialization has not started.");
            }

            const initialization = await vectorInitializationPromise;

            if (!initialization.ready) {
                throw new Error(
                    `Vector index initialization failed: ${initialization.error}`
                );
            }
        }

        return new Promise((resolve, reject) => {
            console.log("[Job search debug] Starting Python worker.");
            const worker = startJobSearchWorker();

            console.log("[Job search debug] Python worker obtained.");
            const activeRequest = { resolve, reject, worker, timer: null };
            jobSearchActiveRequest = activeRequest;
            activeRequest.timer = setTimeout(() => {
                if (jobSearchActiveRequest !== activeRequest) return;
                console.error("[Job search debug] Python worker timed out.");
                finishJobSearchRequest(new Error("Job search timed out. Please try again."));
                worker.kill();
            }, 90000);

            console.log("[Job search debug] Writing request to Python worker.");
            worker.stdin.write(
                JSON.stringify(request) + "\n",
                error => {
                    if (error) {
                        console.error("[Job search debug] Worker stdin write failed:", error.message);
                        finishJobSearchRequest(error);
                    } else {
                        console.log("[Job search debug] Request written to Python worker.");
                    }
                }
            );
        });
    });

    jobSearchQueue = task.catch(() => {});

    return task;
}

// Temporary PDF uploads are stored outside the project.
const upload = multer({
    dest: os.tmpdir(),
    limits: { fileSize: 5 * 1024 * 1024 },
    fileFilter: (req, file, callback) => {
        if (
            path.extname(file.originalname).toLowerCase() !== ".pdf" ||
            file.mimetype !== "application/pdf"
        ) {
            return callback(new Error("Only PDF resumes are supported."));
        }
        callback(null, true);
    }
});


app.use((req, res, next) => {
    const origin = req.headers.origin;

    // Local development origins.
    const isLocalOrigin =
        origin &&
        /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin);

    // Explicit production frontend origins, comma-separated.
    const allowedOrigins = (process.env.FRONTEND_ORIGINS || "")
        .split(",")
        .map(value => value.trim())
        .filter(Boolean);

    if (origin && (isLocalOrigin || allowedOrigins.includes(origin))) {
        res.setHeader("Access-Control-Allow-Origin", origin);
        res.setHeader("Vary", "Origin");
    }

    res.setHeader("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS");
    res.setHeader(
        "Access-Control-Allow-Headers",
        "Content-Type, X-Session-Id"
    );

    if (req.method === "OPTIONS") {
        return res.sendStatus(204);
    }

    next();
});


app.use(express.json({ limit: "1mb" }));

// Email/password authentication routes.
app.use("/api/auth", authRouter);

async function saveUserProfile(userId, profile) {
    await authPool.query(
        `INSERT INTO user_profiles (user_id, profile_data, updated_at)
         VALUES ($1, $2::jsonb, NOW())
         ON CONFLICT (user_id)
         DO UPDATE SET
             profile_data = EXCLUDED.profile_data,
             updated_at = NOW()`,
        [userId, JSON.stringify(profile)]
    );

    candidateProfiles.set(userId, profile);
}

async function requireSession(req, res, next) {
    return requireAuth(req, res, async () => {
        try {
            const result = await authPool.query(
                "SELECT profile_data FROM user_profiles WHERE user_id = $1",
                [req.userId]
            );

            const profile = result.rows[0]?.profile_data || {};
            candidateProfiles.set(req.userId, profile);
            req.sessionId = req.headers["x-session-id"];

            next();
        } catch (error) {
            console.error("Profile loading error:", error.message);
            res.status(500).json({
                success: false,
                error: "Could not load your profile."
            });
        }
    });
}

app.get("/api/profile", requireSession, (req, res) => {
    const profile = candidateProfiles.get(req.userId) || {};
    const profileExists = Object.keys(profile).length > 0;

    res.json({
        success: true,
        profileExists,
        profile: profileExists ? profile : null
    });
});


// Return database-backed statistics for the authenticated Dashboard.
app.get("/api/dashboard/stats", requireSession, async (req, res) => {
    try {
        const result = await authPool.query(`
            SELECT
                COUNT(*)::int AS total_jobs,
                COUNT(*) FILTER (
                    WHERE "IsActive" = 1
                      AND NULLIF(BTRIM("ApplicationURL"), '') IS NOT NULL
                )::int AS eligible_jobs
            FROM job_descriptions
        `);

        const stats = result.rows[0] || {};

        return res.json({
            success: true,
            totalJobs: Number(stats.total_jobs || 0),
            eligibleJobs: Number(stats.eligible_jobs || 0)
        });
    } catch (error) {
        console.error("Dashboard statistics error:", error.message);
        return res.status(500).json({
            success: false,
            error: "Could not load Dashboard statistics."
        });
    }
});

app.get("/api/health", (req, res) => {
    res.json({
        success: true,
        message: "HireSense API running"
    });
});
app.get("/api/ready", async (req, res) => {
    try {
        if (process.env.NODE_ENV === "production") {
            await authPool.query("SELECT 1");
            return res.json({
                success: true,
                ready: true,
                message: "HireSense is ready (PostgreSQL)."
            });
        }
        if (!vectorInitializationPromise) {
            return res.status(503).json({
                success: false,
                ready: false,
                message: "Vector initialization has not started."
            });
        }

        const initialization = await vectorInitializationPromise;

        if (!initialization.ready) {
            return res.status(503).json({
                success: false,
                ready: false,
                message: initialization.error
            });
        }

        return res.json({
            success: true,
            ready: true,
            message: "HireSense is ready."
        });
    } catch (error) {
        return res.status(503).json({
            success: false,
            ready: false,
            message: error.message
        });
    }
});
// Run the Python resume extraction bridge.
function extractResumeProfile(pdfPath) {
    return new Promise((resolve, reject) => {
        fs.readFile(pdfPath, (readError, pdfBuffer) => {
            if (readError) return reject(readError);

            const python = spawn(
                process.env.PYTHON_PATH ||
                    path.join(__dirname, "venv", "bin", "python"),
                ["profile_api_bridge.py"],
                { cwd: __dirname }
            );

            let output = "";
            let errors = "";
            let settled = false;

            const timer = setTimeout(() => {
                if (settled) return;
                settled = true;
                python.kill();
                reject(new Error("Resume analysis timed out. Please try again."));
            }, 90000);

            python.stdout.on("data", data => output += data);
            python.stderr.on("data", data => errors += data);

            python.on("error", error => {
                if (settled) return;
                settled = true;
                clearTimeout(timer);
                reject(error);
            });

            python.on("close", code => {
                if (settled) return;
                settled = true;
                clearTimeout(timer);

                try {
                    const response = JSON.parse(output);
                    if (!response.success) {
                        return reject(new Error(response.error || "Resume analysis failed."));
                    }
                    resolve(response.result);
                } catch {
                    reject(new Error(
                        errors.slice(-2000) || "Invalid response from resume analyzer."
                    ));
                }
            });

            python.stdin.end(JSON.stringify({
                action: "resume",
                resume_base64: pdfBuffer.toString("base64")
            }));
        });
    });
}

// Run the Python GitHub profile analysis bridge.
function analyzeGithubProfile(githubUrl) {
    return new Promise((resolve, reject) => {
        const python = spawn(
            process.env.PYTHON_PATH || path.join(__dirname, "venv", "bin", "python"),
            ["github_profile_bridge.py", githubUrl],
            { cwd: __dirname }
        );

        let output = "";
        let errors = "";

        python.stdout.on("data", data => output += data);
        python.stderr.on("data", data => errors += data);

        python.on("error", reject);

        python.on("close", code => {
            if (code !== 0) {
                return reject(
                    new Error(errors.slice(-2000) || "GitHub analysis failed.")
                );
            }

            try {
                resolve(JSON.parse(output));
            } catch {
                reject(new Error("Invalid response from GitHub analyzer."));
            }
        });
    });
}

// Upload and extract the resume.

app.post(
    "/api/resume/upload",
    requireSession,
    upload.single("resume"),
    async (req, res) => {
        if (!req.file) {
            return res.status(400).json({
                success: false,
                error: "Please select a PDF resume."
            });
        }

        try {
            const profile = await extractResumeProfile(req.file.path);

            if (
                !profile ||
                !profile.resume_text ||
                profile.resume_text.trim().length < 20
            ) {
                throw new Error(
                    "The PDF does not contain enough readable resume text."
                );
            }

            // Merge resume data without overwriting existing GitHub data.
            const existing = candidateProfiles.get(req.userId) || {};

            const resumeSkills =
                profile.resume_skills || profile.skills || [];

            const githubSkills = existing.github_skills || [];

            const mergedProfile = {
                ...existing,
                resume_text: profile.resume_text,
                project_text: profile.project_text || "",
                resume_skills: resumeSkills,
                experience_years: profile.experience_years ?? null,
                preferred_job_type:
                    profile.preferred_job_type ??
                    existing.preferred_job_type ??
                    null
            };

            mergedProfile.skills = [
                ...new Set(
                    [...resumeSkills, ...githubSkills]
                    .filter(skill => typeof skill === "string" && skill.trim())
                    .map(skill => skill.trim())
                )
            ];

            await saveUserProfile(req.userId, mergedProfile);

            res.json({
                success: true,
                message: "Resume analyzed successfully.",
                profile: {
                    active: true,
                    extractedCharacters: profile.resume_text.length,
                    resumeText: profile.resume_text,
                    skills: resumeSkills,
                    experienceYears: profile.experience_years,
                    projects: profile.project_text || "",
                    githubEvidence: existing.github_evidence || []
                }
            });

        } catch (error) {
            console.error("Resume extraction error:", error.message);

            res.status(400).json({
                success: false,
                error: error.message
            });

        } finally {
            fs.promises.unlink(req.file.path).catch(() => {});
        }
    }
);


// Remove resume data while preserving GitHub profile.
app.delete("/api/resume", requireSession, async (req, res) => {
    const profile = candidateProfiles.get(req.userId);

    if (!profile) {
        return res.json({
            success: true,
            personalized: false,
            message: "No resume profile found."
        });
    }

    // Remove only resume-specific information.
    delete profile.resume_text;
    delete profile.project_text;
    delete profile.resume_skills;
    delete profile.experience_years;

    // Rebuild combined skills using GitHub skills.
    const githubSkills = profile.github_skills || [];

    profile.skills = [...new Set(
        githubSkills.filter(
            skill => typeof skill === "string" && skill.trim()
        ).map(skill => skill.trim())
    )];

    // Preserve the profile if GitHub data exists.
    const hasGithubData = Boolean(
        profile.github_username ||
        profile.github_url ||
        (profile.github_repositories || []).length ||
        githubSkills.length ||
        (profile.github_evidence || []).length
    );

    await saveUserProfile(req.userId, hasGithubData ? profile : {});



    res.json({
        success: true,
        personalized: hasGithubData,
        message: hasGithubData
            ? "Resume removed. GitHub profile preserved."
            : "Resume removed. Normal search is active."
    });
});

// Reset resume and GitHub profile data for the authenticated account.
app.delete("/api/profile/reset", requireSession, async (req, res) => {
    try {
        await saveUserProfile(req.userId, {});

        return res.json({
            success: true,
            profileExists: false,
            message: "Profile data cleared successfully."
        });
    } catch (error) {
        console.error("Profile reset error:", error.message);
        return res.status(500).json({
            success: false,
            error: "Could not reset profile."
        });
    }
});

// Analyze GitHub profile and merge it with existing candidate data.
app.post("/api/github/analyze", requireSession, async (req, res) => {
    const githubUrl = req.body.github_url;

    if (typeof githubUrl !== "string" || !githubUrl.trim()) {
        return res.status(400).json({
            success: false,
            error: "GitHub profile URL is required."
        });
    }

    try {
        const githubProfile = await analyzeGithubProfile(githubUrl.trim());

        const existing = candidateProfiles.get(req.userId) || {};

        const githubSkills = githubProfile.github_skills || [];
        const resumeSkills = existing.resume_skills || [];

        const mergedProfile = {
            ...existing,
            ...githubProfile,
            resume_skills: resumeSkills,
            skills: [...new Set(
                [...resumeSkills, ...githubSkills]
                    .filter(skill =>
                        typeof skill === "string" && skill.trim()
                    )
                    .map(skill => skill.trim())
            )]
        };

        await saveUserProfile(req.userId, mergedProfile);

        res.json({
            success: true,
            message: "GitHub profile analyzed successfully.",
            profile: {
                username: githubProfile.github_username,
                name: githubProfile.github_name,
                bio: githubProfile.github_bio,
                publicRepos: githubProfile.github_public_repos,
                followers: githubProfile.github_followers,
                repositories: githubProfile.github_repositories,
                githubSkills,
                githubEvidence: githubProfile.github_evidence,
                githubSkillEvidence: githubProfile.github_skill_evidence,
                githubProjects: githubProfile.github_projects
            }
        });

    } catch (error) {
        console.error("GitHub analysis error:", error.message);

        res.status(400).json({
            success: false,
            error: error.message
        });
    }
});


// Gemini-powered personalized career assistant.
app.post("/api/career-assistant", requireSession, (req, res) => {
    const { message, history = [] } = req.body || {};

    if (typeof message !== "string" || !message.trim()) {
        return res.status(400).json({
            success: false,
            error: "Please enter a question."
        });
    }

    if (message.length > 3000) {
        return res.status(400).json({
            success: false,
            error: "Your question is too long."
        });
    }

    const profile = candidateProfiles.get(req.userId) || {};

    const python = spawn(
        process.env.PYTHON_PATH || path.join(__dirname, "venv", "bin", "python"),
        [`${__dirname}/career_assistant_bridge.py`],
        { cwd: __dirname }
    );

    let output = "";
    let errors = "";

    python.stdout.on("data", data => {
        output += data.toString();
    });

    python.stderr.on("data", data => {
        errors += data.toString();
    });

    python.on("error", error => {
        console.error("Career assistant process error:", error.message);

        if (!res.headersSent) {
            res.status(500).json({
                success: false,
                error: "Could not start the AI career assistant."
            });
        }
    });

    python.on("close", code => {
        if (res.headersSent) return;

        if (errors.trim()) {
            console.error("Career assistant logs:", errors.trim());
        }

        try {
            const result = JSON.parse(output);

            if (code !== 0 || !result.success) {
                return res.status(502).json({
                    success: false,
                    error: result.error || "The AI assistant could not generate a response."
                });
            }

            return res.json(result);
        } catch (error) {
            console.error("Career assistant response error:", error.message);

            return res.status(502).json({
                success: false,
                error: "Invalid response from the AI career assistant."
            });
        }
    });

    python.stdin.on("error", error => {
        console.error("Career assistant input error:", error.message);
    });

    python.stdin.end(JSON.stringify({
        message: message.trim(),
        history: Array.isArray(history) ? history.slice(-8) : [],
        profile
    }));
});

// Search jobs using only the profile stored by this server.
app.post("/api/jobs/search", async (req, res) => {

    const {
        query,
        top_k = 10,
        location = null,
        job_type = null,
        experience_level = null,
        source = null,
        require_application_url = false,
        exclude_kaggle = false
    } = req.body;

    if (typeof query !== "string" || !query.trim()) {
        return res.status(400).json({
            success: false,
            error: "Query is required"
        });
    }

    if (!Number.isInteger(top_k) || top_k < 1 || top_k > 100) {
        return res.status(400).json({
            success: false,
            error: "Invalid top_k"
        });
    }

    console.log("[Job search debug] Request entered Express route.");

    const sessionId = req.headers["x-session-id"];
    let candidateProfile = null;

    if (
        typeof sessionId === "string" &&
        /^[a-f0-9]{64}$/.test(sessionId)
    ) {
        const tokenHash = createHash("sha256")
            .update(sessionId)
            .digest("hex");

        console.log("[Job search debug] Starting PostgreSQL session lookup.");

        const profileResult = await authPool.query(
            `SELECT p.profile_data
             FROM user_sessions s
             JOIN user_profiles p ON p.user_id = s.user_id
             WHERE s.token_hash = $1
               AND s.expires_at > NOW()`,
            [tokenHash]
        );

        candidateProfile = profileResult.rows[0]?.profile_data || null;
        console.log("[Job search debug] PostgreSQL session lookup completed.");
    }

    try {
        const result = await runJobSearchWorker({
            query,
            top_k,
            location,
            job_type,
            experience_level,
            source,
            candidate_profile: candidateProfile,
            require_application_url,
            exclude_kaggle: exclude_kaggle === true
        });

        if (!Array.isArray(result.jobs)) {
            throw new Error("Invalid jobs response from Python worker.");
        }

        console.log(`[Job search debug] Sending HTTP response; jobs=${result.jobs.length}`);

        res.json({
            success: true,
            count: result.jobs.length,
            personalized: Boolean(candidateProfile),
            jobs: result.jobs
        });
    } catch (error) {
        console.error("Python job-search worker error:", error.message);

        if (!res.headersSent) {
            res.status(
                error.code === "VECTOR_INDEX_NOT_READY" ? 503 : 500
            ).json({
                success: false,
                error: error.code === "VECTOR_INDEX_NOT_READY"
                    ? "Job search is temporarily unavailable"
                    : "Python search failed",
                details: error.message.slice(-3000)
            });
        }
    }
});

// Serve the HireSense frontend from the same Express service.
app.get("/", (req, res) => {
    res.sendFile(path.join(__dirname, "index.html"));
});

app.get("/style.css", (req, res) => {
    res.sendFile(path.join(__dirname, "style.css"));
});

app.get("/script.js", (req, res) => {
    res.sendFile(path.join(__dirname, "script.js"));
});

// JSON errors for upload middleware.
app.use((error, req, res, next) => {
    if (error instanceof multer.MulterError || error.message) {
        return res.status(400).json({
            success: false,
            error: error.message
        });
    }
    next(error);
});

// Start synchronization once without blocking the HTTP server.
if (process.env.NODE_ENV === "production") {
    console.log("Production mode: skipping ChromaDB synchronization.");
    vectorInitializationPromise = Promise.resolve({
        ready: true,
        error: null
    });
} else {
    vectorInitializationPromise = initializeVectorIndex().then(
        () => ({ ready: true, error: null }),
        error => {
            console.error(
                "Vector index initialization failed:",
                error.message
            );
            return { ready: false, error: error.message };
        }
    );
}

const server = app.listen(PORT, () => {
    console.log(`HireSense API running on port ${PORT}`);
});

let isShuttingDown = false;

async function gracefulShutdown(signal) {
    if (isShuttingDown) return;
    isShuttingDown = true;

    console.log(`${signal} received. Shutting down HireSense...`);

    server.close(async () => {
        try {
            const worker = jobSearchWorker;

            if (
                worker &&
                worker.exitCode === null &&
                worker.signalCode === null
            ) {
                await new Promise(resolve => {
                    const timer = setTimeout(() => {
                        if (
                            worker.exitCode === null &&
                            worker.signalCode === null
                        ) {
                            worker.kill();
                        }
                        resolve();
                    }, 5000);

                    worker.once("close", () => {
                        clearTimeout(timer);
                        resolve();
                    });

                    worker.stdin.end();
                });
            }

            await authPool.end();
            console.log("HireSense shutdown completed.");
            process.exitCode = 0;
        } catch (error) {
            console.error("Shutdown error:", error.message);
            process.exitCode = 1;
        }
    });
}

process.on("SIGTERM", () => gracefulShutdown("SIGTERM"));
process.on("SIGINT", () => gracefulShutdown("SIGINT"));
