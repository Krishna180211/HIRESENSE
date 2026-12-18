const express = require("express");
const { spawn } = require("child_process");

const app = express();
const PORT = 3000;

app.use((req, res, next) => {
    const allowedOrigins = [
        "http://127.0.0.1:5501",
        "http://localhost:5501"
    ];

    const origin = req.headers.origin;

    if (allowedOrigins.includes(origin)) {
        res.setHeader("Access-Control-Allow-Origin", origin);
        res.setHeader("Vary", "Origin");
    }

    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type");

    if (req.method === "OPTIONS") {
        return res.sendStatus(204);
    }

    next();
});

app.use(express.json());

app.get("/api/health", (req, res) => {
    res.json({ success: true, message: "HireSense API running" });
});

app.post("/api/jobs/search", (req, res) => {
    const {
        query,
        top_k = 10,
        location = null,
        job_type = null,
        experience_level = null,
        source = null,
        candidate_profile = null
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

    const python = spawn(
        process.env.PYTHON_PATH || "python3",
        ["hiresense_api_bridge.py"],
        { cwd: __dirname }
    );

    let output = "";
    let errors = "";
    let finished = false;

    python.stdout.on("data", data => output += data);
    python.stderr.on("data", data => errors += data);

    python.on("error", error => {
        if (finished) return;
        finished = true;
        res.status(500).json({ success: false, error: error.message });
    });

    python.on("close", code => {
        if (finished) return;
        finished = true;

        if (code !== 0) {
            console.error(errors);
            return res.status(500).json({
                success: false,
                error: "Python search failed",
                details: errors.slice(-3000)
            });
        }

        try {
            const result = JSON.parse(output);
            res.json({
                success: true,
                count: result.jobs.length,
                jobs: result.jobs
            });
        } catch (error) {
            res.status(500).json({
                success: false,
                error: "Invalid Python response"
            });
        }
    });

    python.stdin.on("error", error => {
        console.error(error.message);
    });

    python.stdin.end(JSON.stringify({
        query,
        top_k,
        location,
        job_type,
        experience_level,
        source,
        candidate_profile
    }));
});

app.listen(PORT, () => {
    console.log(`HireSense API running on port ${PORT}`);
});
