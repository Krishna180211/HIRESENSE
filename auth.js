const express = require("express");
const { Pool } = require("pg");
const fs = require("fs");
const path = require("path");
const bcrypt = require("bcryptjs");
const {
    randomBytes,
    randomUUID,
    createHash
} = require("crypto");

const router = express.Router();

const pool = new Pool({
    host: process.env.PGHOST,
    port: Number(process.env.PGPORT || 5432),
    database: process.env.PGDATABASE,
    user: process.env.PGUSER,
    password: process.env.PGPASSWORD,
    ssl: {
        ca: fs.readFileSync(
            process.env.PGSSLROOTCERT ||
            path.join(__dirname, "certs", "prod-ca-2021.crt"),
            "utf8"
        ),
        rejectUnauthorized: true
    },
    max: 10
});

const SESSION_DAYS = 30;

function hashToken(token) {
    return createHash("sha256").update(token).digest("hex");
}

function validEmail(email) {
    return typeof email === "string" &&
        email.length <= 254 &&
        /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

function createToken() {
    return randomBytes(32).toString("hex");
}

async function createSession(userId) {
    const token = createToken();
    const tokenHash = hashToken(token);

    await pool.query(
        `INSERT INTO user_sessions
         (id, user_id, token_hash, expires_at)
         VALUES ($1, $2, $3, NOW() + INTERVAL '30 days')`,
        [randomUUID(), userId, tokenHash]
    );

    return token;
}

router.post("/signup", async (req, res) => {
    try {
        const { email, password } = req.body || {};

        if (!validEmail(email)) {
            return res.status(400).json({
                success: false,
                error: "Enter a valid email address."
            });
        }

        if (typeof password !== "string" ||
            password.length < 8 ||
            password.length > 72) {
            return res.status(400).json({
                success: false,
                error: "Password must contain 8–72 characters."
            });
        }

        const normalizedEmail = email.trim().toLowerCase();
        const passwordHash = await bcrypt.hash(password, 12);
        const userId = randomUUID();

        await pool.query(
            `INSERT INTO users (id, email, password_hash)
             VALUES ($1, $2, $3)`,
            [userId, normalizedEmail, passwordHash]
        );

        await pool.query(
            `INSERT INTO user_profiles (user_id, profile_data)
             VALUES ($1, '{}'::jsonb)`,
            [userId]
        );

        const token = await createSession(userId);

        return res.status(201).json({
            success: true,
            message: "Account created successfully.",
            sessionId: token,
            user: {
                id: userId,
                email: normalizedEmail
            }
        });

    } catch (error) {
        if (error.code === "23505") {
            return res.status(409).json({
                success: false,
                error: "An account with this email already exists."
            });
        }

        console.error("Signup error:", error.message);

        return res.status(500).json({
            success: false,
            error: "Could not create your account."
        });
    }
});

router.post("/login", async (req, res) => {
    try {
        const { email, password } = req.body || {};

        if (!validEmail(email) ||
            typeof password !== "string" ||
            password.length > 72) {
            return res.status(400).json({
                success: false,
                error: "Enter a valid email and password."
            });
        }

        const result = await pool.query(
            `SELECT id, email, password_hash
             FROM users
             WHERE email = $1`,
            [email.trim().toLowerCase()]
        );

        const user = result.rows[0];

        if (!user || !(await bcrypt.compare(password, user.password_hash))) {
            return res.status(401).json({
                success: false,
                error: "Incorrect email or password."
            });
        }

        const token = await createSession(user.id);

        return res.json({
            success: true,
            message: "Login successful.",
            sessionId: token,
            user: {
                id: user.id,
                email: user.email
            }
        });

    } catch (error) {
        console.error("Login error:", error.message);

        return res.status(500).json({
            success: false,
            error: "Could not log in."
        });
    }
});


// REQUEST A PASSWORD RESET
router.post("/forgot-password", async (req, res) => {
    try {
        const { email } = req.body || {};

        if (!validEmail(email)) {
            return res.status(400).json({
                success: false,
                error: "Enter a valid email address."
            });
        }

        const normalizedEmail = email.trim().toLowerCase();

        const result = await pool.query(
            "SELECT id, email FROM users WHERE email = $1",
            [normalizedEmail]
        );

        const user = result.rows[0];

        if (user) {
            const recentRequests = await pool.query(
                `SELECT COUNT(*)::int AS count
                 FROM password_reset_tokens
                 WHERE user_id = $1
                   AND created_at > NOW() - INTERVAL '1 hour'`,
                [user.id]
            );

            if (recentRequests.rows[0].count < 3) {
                const token = createToken();
                const tokenHash = hashToken(token);

                await pool.query(
                    `DELETE FROM password_reset_tokens
                     WHERE user_id = $1 AND used_at IS NULL`,
                    [user.id]
                );

                await pool.query(
                    `INSERT INTO password_reset_tokens
                     (id, user_id, token_hash, expires_at)
                     VALUES ($1, $2, $3, NOW() + INTERVAL '30 minutes')`,
                    [randomUUID(), user.id, tokenHash]
                );

                const baseUrl = process.env.APP_BASE_URL;
                const sender = process.env.EMAIL_FROM;
                const apiKey = process.env.RESEND_API_KEY;

                if (!baseUrl || !sender || !apiKey) {
                    console.error("Password reset email configuration is incomplete.");
                } else {
                    const resetUrl =
                        `${baseUrl.replace(/\/+$/, "")}/index.html?resetToken=${token}`;

                    try {
                        const emailResponse = await fetch(
                            "https://api.resend.com/emails",
                            {
                                method: "POST",
                                headers: {
                                    "Authorization": `Bearer ${apiKey}`,
                                    "Content-Type": "application/json"
                                },
                                body: JSON.stringify({
                                    from: sender,
                                    to: [user.email],
                                    subject: "Reset your HireSense password",
                                    html: `
                                        <div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;padding:24px;color:#222">
                                            <h2>Reset your HireSense password</h2>
                                            <p>We received a request to reset your password.</p>
                                            <p>
                                                <a href="${resetUrl}"
                                                   style="display:inline-block;padding:12px 20px;background:#e34b4b;color:white;text-decoration:none;border-radius:6px">
                                                    Reset Password
                                                </a>
                                            </p>
                                            <p>This link expires in 30 minutes and can only be used once.</p>
                                            <p>If you did not request this, you can ignore this email.</p>
                                        </div>
                                    `
                                })
                            }
                        );

                        if (!emailResponse.ok) {
                            const details = await emailResponse.text();
                            console.error(
                                "Resend email failed:",
                                emailResponse.status,
                                details
                            );
                        }
                    } catch (emailError) {
                        console.error(
                            "Password reset email request failed:",
                            emailError.message
                        );
                    }
                }
            }
        }

        return res.json({
            success: true,
            message: "If an account exists for that email, a password reset link will be sent."
        });

    } catch (error) {
        console.error("Forgot password error:", error.message);

        return res.status(500).json({
            success: false,
            error: "Could not process the password reset request."
        });
    }
});


// RESET PASSWORD USING A SINGLE-USE TOKEN
router.post("/reset-password", async (req, res) => {
    const { token, password } = req.body || {};

    if (typeof token !== "string" ||
        !/^[a-f0-9]{64}$/.test(token)) {
        return res.status(400).json({
            success: false,
            error: "Invalid or expired reset link."
        });
    }

    if (typeof password !== "string" ||
        password.length < 8 ||
        password.length > 72) {
        return res.status(400).json({
            success: false,
            error: "Password must contain 8–72 characters."
        });
    }

    const client = await pool.connect();

    try {
        await client.query("BEGIN");

        const result = await client.query(
            `SELECT id, user_id
             FROM password_reset_tokens
             WHERE token_hash = $1
               AND used_at IS NULL
               AND expires_at > NOW()
             FOR UPDATE`,
            [hashToken(token)]
        );

        if (!result.rows.length) {
            await client.query("ROLLBACK");

            return res.status(400).json({
                success: false,
                error: "Invalid or expired reset link."
            });
        }

        const resetRecord = result.rows[0];
        const passwordHash = await bcrypt.hash(password, 12);

        await client.query(
            "UPDATE users SET password_hash = $1 WHERE id = $2",
            [passwordHash, resetRecord.user_id]
        );

        await client.query(
            `UPDATE password_reset_tokens
             SET used_at = NOW()
             WHERE id = $1`,
            [resetRecord.id]
        );

        await client.query(
            "DELETE FROM user_sessions WHERE user_id = $1",
            [resetRecord.user_id]
        );

        await client.query(
            `DELETE FROM password_reset_tokens
             WHERE user_id = $1 AND id <> $2`,
            [resetRecord.user_id, resetRecord.id]
        );

        await client.query("COMMIT");

        return res.json({
            success: true,
            message: "Password reset successfully. Please sign in with your new password."
        });

    } catch (error) {
        await client.query("ROLLBACK");
        console.error("Reset password error:", error.message);

        return res.status(500).json({
            success: false,
            error: "Could not reset your password."
        });
    } finally {
        client.release();
    }
});

async function requireAuth(req, res, next) {
    try {
        const token = req.headers["x-session-id"];

        if (typeof token !== "string" ||
            !/^[a-f0-9]{64}$/.test(token)) {
            return res.status(401).json({
                success: false,
                error: "Please log in to continue."
            });
        }

        const result = await pool.query(
            `SELECT s.user_id, u.email
             FROM user_sessions s
             JOIN users u ON u.id = s.user_id
             WHERE s.token_hash = $1
               AND s.expires_at > NOW()`,
            [hashToken(token)]
        );

        if (!result.rows.length) {
            return res.status(401).json({
                success: false,
                error: "Your login session has expired. Please log in again."
            });
        }

        req.userId = result.rows[0].user_id;
        req.userEmail = result.rows[0].email;

        next();

    } catch (error) {
        console.error("Authentication error:", error.message);

        return res.status(500).json({
            success: false,
            error: "Authentication service unavailable."
        });
    }
}

router.get("/me", requireAuth, (req, res) => {
    res.json({
        success: true,
        user: {
            id: req.userId,
            email: req.userEmail
        }
    });
});

router.post("/logout", async (req, res) => {
    try {
        const token = req.headers["x-session-id"];

        if (typeof token === "string" &&
            /^[a-f0-9]{64}$/.test(token)) {
            await pool.query(
                "DELETE FROM user_sessions WHERE token_hash = $1",
                [hashToken(token)]
            );
        }

        res.json({
            success: true,
            message: "Logged out successfully."
        });

    } catch (error) {
        console.error("Logout error:", error.message);

        res.status(500).json({
            success: false,
            error: "Could not log out."
        });
    }
});

module.exports = {
    router,
    requireAuth,
    pool
};
