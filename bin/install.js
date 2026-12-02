#!/usr/bin/env node

const { spawnSync } = require("node:child_process");

// Read package name
const packageName = process.argv[2]?.toLowerCase();

// Validate package name
if (packageName !== "openvals") {
    console.error("Usage: npx install openvals");
    process.exit(1);
}

console.log("Starting OpenVals installation...");

// Check Python availability
const pythonCheck = spawnSync(
    "python",
    ["--version"],
    { stdio: "inherit" }
);

if (pythonCheck.error || pythonCheck.status !== 0) {
    console.error("Python is not available.");
    process.exit(1);
}

// Check pip availability
const pipCheck = spawnSync(
    "python",
    ["-m", "pip", "--version"],
    { stdio: "inherit" }
);

if (pipCheck.error || pipCheck.status !== 0) {
    console.error("pip is not available.");
    process.exit(1);
}

// Install OpenVals from PyPI
const result = spawnSync(
    "python",
    ["-m", "pip", "install", "openvals"],
    { stdio: "inherit" }
);

// Validate installation
if (result.error || result.status !== 0) {
    console.error("OpenVals installation failed.");
    process.exit(1);
}

console.log("OpenVals installation completed successfully.");